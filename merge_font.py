#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把一款英文字体（如 Fira Code）的字形合并进一款中文字体（如汇文港黑）。

默认规则：
  * 中文字体已有、英文字体也有的码位   -> 用英文字体的字形替换
  * 英文字体没有的码位                 -> 保留中文字体原字形
  * 中文字体没有、英文字体有的码位     -> 补充进来（--no-add-missing 可关闭）
  * CJK 标点、私用区等默认保留中文字体原字形

可选规则：
  * --keep-digits   数字（Nd）保留中文字体原字形
  * --keep-punct    标点（P*）保留中文字体原字形
  * --condense K    新字形横向压缩到 K 倍（auto = 按中文字体原生字宽自动计算），
                    同时收窄字符前进宽度，让英文更紧凑

用法：
  python merge_font.py --base 汇文港黑.ttf --over FiraCode-Regular.ttf --out out.ttf
"""
import argparse
import sys
import time
import unicodedata

from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.misc.roundTools import otRound

# 替换时保留中文字体原字形的区块（CJK 标点、全角/半角形式、私用区等）
KEEP_RANGES = [
    (0x2E80, 0x2FFF),   # CJK 部首
    (0x3000, 0x303F),   # CJK 标点（「」等）
    (0x3040, 0x30FF),   # 假名
    (0x3100, 0x31FF),   # 注音/部首扩展
    (0x3200, 0x33FF),   # 带圈 CJK
    (0xF900, 0xFAFF),   # 兼容汉字
    (0xFE30, 0xFE4F),   # CJK 兼容形式
    (0xFF00, 0xFFEF),   # 半角/全角形式
    (0xE000, 0xF8FF),   # 私用区
    (0x1F000, 0x1FAFF), # 麻将/emoji 等
    (0x20000, 0x3FFFF), # 扩展 B 以后
]

# 补充码位时跳过的 Unicode 类别：控制符、格式符、代理、私用、未分配、行/段分隔
SKIP_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}


def in_ranges(cp, ranges):
    return any(lo <= cp <= hi for lo, hi in ranges)


def glyph_to_simple(glyph_set, name, sx, sy):
    """把源字体字形（可能是复合字形）展开、缩放，生成新的简单 TrueType 字形。"""
    rec = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(rec)
    pen = TTGlyphPen(None)
    transform = TransformPen(RoundingPen(pen, otRound), (sx, 0, 0, sy, 0, 0))
    rec.replay(transform)
    return pen.glyph()


def repair_metrics_table(font, tag, header_tag):
    """部分手工修补过的字体，hmtx/vmtx 会少几个字节，按理论长度补零后重新解析。"""
    from fontTools.ttLib.tables._h_m_t_x import table__h_m_t_x
    from fontTools.ttLib.tables._v_m_t_x import table__v_m_t_x
    entry = font.reader.tables[tag]
    font.reader.file.seek(entry.offset)
    data = font.reader.file.read(entry.length)
    num_glyphs = font["maxp"].numGlyphs
    header = font[header_tag]
    n_metrics = header.numberOfHMetrics if tag == "hmtx" else header.numberOfVMetrics
    expected = n_metrics * 4 + (num_glyphs - n_metrics) * 2
    if len(data) != expected:
        data = (data + b"\x00" * expected)[:expected]
        print("warning: repaired '%s' table (%d -> %d bytes)" % (tag, entry.length, expected))
    table = (table__v_m_t_x if tag == "vmtx" else table__h_m_t_x)()
    table.decompile(data, font)
    font.tables[tag] = table
    return table


def set_name(font, name_id, value_en, value_zh=None):
    name = font["name"]
    name.setName(value_en, name_id, 3, 1, 0x409)
    try:
        name.setName(value_en, name_id, 1, 0, 0)
    except Exception:
        pass
    if value_zh:
        name.setName(value_zh, name_id, 3, 1, 0x804)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="中文字体（底字体）")
    ap.add_argument("--over", required=True, help="英文字体（覆盖字体）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default="fira", help="新字形名前缀")
    ap.add_argument("--scale", type=float, default=None, help="纵向缩放，默认按 UPM 自动计算")
    ap.add_argument("--condense", default="1.0",
                    help="横向压缩系数；auto=按底字体原生字宽自动计算，1.0=不压缩")
    ap.add_argument("--no-add-missing", action="store_true", help="不补充英文字体独有的码位")
    ap.add_argument("--replace-all", action="store_true", help="连 CJK 标点/PUA 也一起替换")
    ap.add_argument("--keep-digits", action="store_true", help="数字保留底字体原字形")
    ap.add_argument("--keep-punct", action="store_true", help="标点保留底字体原字形")
    ap.add_argument("--family-en", default=None, help="新的英文字体家族名")
    ap.add_argument("--family-zh", default=None, help="新的中文字体家族名")
    ap.add_argument("--ps-name", default=None, help="新的 PostScript 名")
    ap.add_argument("--family-suffix", default=" Fira", help="未指定家族名时追加的后缀")
    ap.add_argument("--ps-suffix", default="Fira", help="未指定 PostScript 名时使用的前缀")
    args = ap.parse_args()

    base = TTFont(args.base)
    over = TTFont(args.over)
    if "glyf" not in base or "glyf" not in over:
        sys.exit("目前只支持 TrueType 轮廓（glyf）字体")

    base_upem = base["head"].unitsPerEm
    over_upem = over["head"].unitsPerEm
    sy = args.scale if args.scale else base_upem / over_upem

    base_cmap = base.getBestCmap()
    over_cmap = over.getBestCmap()
    over_glyph_set = over.getGlyphSet()
    base_glyf = base["glyf"]
    base_hmtx = base["hmtx"]
    has_vmtx = "vmtx" in base
    if has_vmtx:
        try:
            vmtx = base["vmtx"]
        except Exception:
            vmtx = repair_metrics_table(base, "vmtx", "vhea")
        vhea = base["vhea"]
        default_v_adv = base_upem

    keep_ranges = [] if args.replace_all else list(KEEP_RANGES)

    def keep_from_base(cp):
        if args.replace_all or in_ranges(cp, keep_ranges):
            return True
        cat = unicodedata.category(chr(cp))
        if args.keep_digits and cat == "Nd":
            return True
        if args.keep_punct and cat.startswith("P"):
            return True
        return False

    replace_cps = []
    for cp in sorted(set(base_cmap) & set(over_cmap)):
        if cp < 0x20 or 0x7F <= cp <= 0x9F:
            continue
        if keep_from_base(cp):
            continue
        replace_cps.append(cp)

    add_cps = []
    if not args.no_add_missing:
        for cp in sorted(set(over_cmap) - set(base_cmap)):
            if cp < 0x20 or 0x7F <= cp <= 0x9F:
                continue
            if in_ranges(cp, keep_ranges):
                continue
            if unicodedata.category(chr(cp)) in SKIP_CATEGORIES:
                continue
            add_cps.append(cp)

    # 横向压缩系数：auto 时用“被替换字母在底字体里的平均字宽 / 英文字体字宽”
    if args.condense == "auto":
        ascii_letters = [cp for cp in replace_cps
                         if 0x41 <= cp <= 0x5A or 0x61 <= cp <= 0x7A]
        letter_cps = [cp for cp in replace_cps if unicodedata.category(chr(cp)).startswith("L")]
        sample = ascii_letters or letter_cps or replace_cps
        native = [base_hmtx[base_cmap[cp]][0] for cp in sample]
        over_advs = [over["hmtx"][over_cmap[cp]][0] for cp in sample]
        over_advs = [a for a in over_advs if a > 0]
        target = sum(native) / len(native)
        k = target / (sum(over_advs) / len(over_advs) * sy)
        print("auto condense: native ASCII letters avg=%.1f, fira avg=%.1f -> k=%.4f"
              % (target, sum(over_advs) / len(over_advs) * sy, k))
    else:
        k = float(args.condense)
    sx = sy * k

    mapping = {}
    new_names = []
    used = set(base.getGlyphOrder())

    for cp in replace_cps + add_cps:
        src = over_cmap[cp]
        new = "%s.%s" % (args.prefix, src)
        n = 1
        while new in used:
            new = "%s.%s.%d" % (args.prefix, src, n)
            n += 1
        used.add(new)

        glyph = glyph_to_simple(over_glyph_set, src, sx, sy)
        glyph.recalcBounds(base_glyf)
        base_glyf.glyphs[new] = glyph

        adv = over["hmtx"][src][0]
        lsb = glyph.xMin if glyph.numberOfContours else 0
        base_hmtx.metrics[new] = (otRound(adv * sx), lsb)

        if has_vmtx:
            top = vhea.ascent
            ymax = glyph.yMax if glyph.numberOfContours else 0
            vmtx.metrics[new] = (default_v_adv, otRound(top - ymax))

        mapping[cp] = new
        new_names.append(new)

    for table in base["cmap"].tables:
        if table.format in (4, 6):
            table.cmap.update({cp: name for cp, name in mapping.items() if cp <= 0xFFFF})
        elif table.format == 12:
            table.cmap.update(mapping)
        elif table.format == 0:
            table.cmap.update({cp: name for cp, name in mapping.items() if cp <= 0xFF})

    order = list(base.getGlyphOrder()) + new_names
    base.setGlyphOrder(order)
    base["maxp"].numGlyphs = len(order)
    base["hhea"].numberOfHMetrics = len(base_hmtx.metrics)
    if has_vmtx:
        base["vhea"].numberOfVMetrics = len(vmtx.metrics)
    if base["post"].formatType == 2.0:
        base["post"].glyphOrder = order

    old_family = base["name"].getDebugName(1) or "CJK"
    old_zh = None
    for rec in base["name"].names:
        if rec.nameID == 1 and rec.langID == 0x804:
            old_zh = rec.toUnicode()
    family_en = args.family_en or (old_family + args.family_suffix)
    family_zh = args.family_zh or (old_zh + args.family_suffix if old_zh else None)
    psm = args.ps_name or (
        (base["name"].getDebugName(6) or "CJK-Regular").split("-")[0] + "-" + args.ps_suffix)

    set_name(base, 1, family_en, family_zh)
    set_name(base, 2, "Regular")
    set_name(base, 3, family_en + " " + psm + " 1.0", family_zh)
    set_name(base, 4, family_en + " Regular", family_zh)
    set_name(base, 6, psm)
    set_name(base, 16, family_en, family_zh)
    set_name(base, 17, "Regular")

    base["head"].modified = time.time() + 2082844800

    base.save(args.out)
    print("base upem=%d, over upem=%d, scale_y=%.4f, scale_x=%.4f (condense=%.3f)"
          % (base_upem, over_upem, sy, sx, k))
    print("replaced=%d added=%d total glyphs=%d" % (len(replace_cps), len(add_cps), len(order)))
    print("saved:", args.out)


if __name__ == "__main__":
    main()
