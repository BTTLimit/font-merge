#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把「汇文港黑 字幕栏」里的数字 0 换成 Fira Code 的 0（带斜杠），
其余字符不动，另存为「汇文港黑 编辑框」。

数字 0 的前进宽度沿用底字体原来的 626（而不是 Fira 的等宽 600），
这样只换字形、不改变原有数字的排布节奏。
"""
import sys
import time

from fontTools.ttLib import TTFont

from merge_font import glyph_to_simple, set_name

BASE = r"C:\Users\22710\Documents\deepseek-harness\default-workspace\font-demo\HuiwenHKHei-ZiMuLan.ttf"
OVER = r"C:\Windows\Fonts\FiraCode-Regular.ttf"
OUT = r"C:\Users\22710\Documents\deepseek-harness\default-workspace\font-demo\HuiwenHKHei-BianJiKuang.ttf"

ZERO = 0x30


def main():
    base = TTFont(BASE)
    over = TTFont(OVER)

    base_cmap = base.getBestCmap()
    old_name = base_cmap[ZERO]
    old_adv = base["hmtx"][old_name][0]
    print("old zero: %s adv=%d" % (old_name, old_adv))

    over_cmap = over.getBestCmap()
    src = over_cmap[ZERO]
    sy = base["head"].unitsPerEm / over["head"].unitsPerEm
    sx = old_adv / over["hmtx"][src][0]      # 填满原来的字宽
    print("scale x=%.4f y=%.4f" % (sx, sy))

    glyph = glyph_to_simple(over.getGlyphSet(), src, sx, sy)
    glyph.recalcBounds(base["glyf"])

    new = "fira.zero"
    order = base.getGlyphOrder()
    while new in order:
        new += ".alt"
    base["glyf"].glyphs[new] = glyph

    lsb = glyph.xMin if glyph.numberOfContours else 0
    base["hmtx"].metrics[new] = (old_adv, lsb)
    if "vmtx" in base:
        vhea = base["vhea"]
        ymax = glyph.yMax if glyph.numberOfContours else 0
        base["vmtx"].metrics[new] = (base["head"].unitsPerEm, vhea.ascent - ymax)

    for table in base["cmap"].tables:
        if table.format in (4, 6, 12):
            table.cmap[ZERO] = new

    order = list(order) + [new]
    base.setGlyphOrder(order)
    base["maxp"].numGlyphs = len(order)
    base["hhea"].numberOfHMetrics = len(base["hmtx"].metrics)
    if "vmtx" in base:
        base["vhea"].numberOfVMetrics = len(base["vmtx"].metrics)
    if base["post"].formatType == 2.0:
        base["post"].glyphOrder = order

    set_name(base, 1, "Huiwen-HKHei BianJiKuang", "汇文港黑 编辑框")
    set_name(base, 2, "Regular")
    set_name(base, 3, "Huiwen-HKHei BianJiKuang HuiwenHKHei-BianJiKuang 1.0", "汇文港黑 编辑框")
    set_name(base, 4, "Huiwen-HKHei BianJiKuang Regular", "汇文港黑 编辑框")
    set_name(base, 6, "HuiwenHKHei-BianJiKuang")
    set_name(base, 16, "Huiwen-HKHei BianJiKuang", "汇文港黑 编辑框")
    set_name(base, 17, "Regular")

    base["head"].modified = time.time() + 2082844800
    base.save(OUT)
    print("saved:", OUT, "glyphs:", len(order))


if __name__ == "__main__":
    main()
