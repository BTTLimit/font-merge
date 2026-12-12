# 字体合并脚本（中文底字体 + 英文字体）

把一个英文字体的字形合进中文字体，并按底字体的原生字宽把英文压紧，做出「中英混排、等宽对齐」的字幕字体。

## 功能

- 按底字体 ASCII 字宽自动算压缩比（`--condense auto`），两个英文字母 ≈ 一个汉字
- 数字、CJK 标点、私用区默认保留底字体字形（可 `--replace-all`）
- 英文字体独有的字符自动补进来（`--no-add-missing` 可关）
- 自动修复底字体不规范的 `vmtx` 表，输出字体比原字体更规范

## 安装

```bash
pip install fonttools
```

仓库里只有脚本，**不含字体文件**（授权原因见本页折叠部分）。

## 使用

```bash
python merge_font.py --base 汇文港黑.ttf --over FiraCode-Regular.ttf --out out.ttf
python patch_zero.py   # 可选：把数字 0 换成斜杠 0
```

参数：`--condense auto|0.9`、`--keep-digits`、`--keep-punct`、`--no-add-missing`、`--replace-all`、`--scale 0.5`。

## 参与程度

| 环节 | 谁做的 |
| --- | --- |
| 需求、方向、验收 | 用户 |
| 代码实现、文档、调试 | AI（DeepSeek Harness 会话） |

合并算法与脚本由 AI 写；字体能不能公开发布由你拍板（见 NOTICE）。

> 仓库的提交作者都是账号本人——AI 没有独立账号，所以参与程度只能这样说明，`git log` 里看不出来。

<details>
<summary>详细说明（原有内容）</summary>

把一个英文字体的字形合进中文字体，并按底字体的原生字宽把英文压紧，做出「中英混排、等宽对齐」的字幕字体。

最初是为了把 **Fira Code** 的字母合进 **汇文港黑**，做成等宽字幕字体（英文 506 / 汉字 1000，两个英文字母 ≈ 一个汉字宽）。

> 本仓库**只放脚本，不附带任何字体文件**，原因见 [NOTICE.md](NOTICE.md)。

## 用法

```bash
pip install fonttools

python merge_font.py --base 汇文港黑.ttf --over FiraCode-Regular.ttf --out out.ttf
```

可选参数：

| 参数 | 说明 |
| --- | --- |
| `--condense auto` | 按底字体原生 ASCII 字宽自动算压缩比 |
| `--condense 0.9` | 手动指定压缩比（1.0 = 不压缩） |
| `--keep-digits` | 数字保留底字体字形 |
| `--keep-punct` | 标点保留底字体字形 |
| `--no-add-missing` | 只替换，不补充英文字体独有的字符 |
| `--replace-all` | 连 CJK 标点、私用区也一起替换 |
| `--scale 0.5` | 手动指定纵向缩放（默认按 UPM 计算） |

`patch_zero.py` 是配套小工具：在合并结果上把数字 `0` 换成带斜杠的 0，方便在字幕编辑框里和时间轴区分；`1` 仍是底字体字形。用法见脚本头部注释。

## 默认合并规则

| 码位情况 | 结果 |
| --- | --- |
| 中文字体和英文字体都有 | 用英文字体字形替换 |
| 只有中文字体有 | 保留原字形 |
| 只有英文字体有 | 补进来（`--no-add-missing` 可关） |
| CJK 标点、私用区 | 默认保留中文字体原字形 |

## 已知限制

- 底字体的 `vmtx` 表本身可能不规范（比标准少 2 字节，`fontTools` 会直接报错）。脚本会自动补零修复并在输出字体里写回完整的 `vmtx`。
- **不合并 Fira Code 的编程连字**（`->`、`=>`、`!=` 等）：连字靠 `calt` 实现，这里只搬字形，没有合并 GSUB。
- 字距（kerning）仍来自底字体，Fira 的 GPOS 未合并。
- 新字形是展开后的简单轮廓、无 hinting；11–16 px 小字号实测可读。
- 只做 Regular 一个字重。

## 为什么没有成品字体

见 [NOTICE.md](NOTICE.md) —— 两个上游字体对「修改后再分发」的要求不同，合并产物能不能公开分发要单独确认。

## 许可

脚本本身 [MIT](LICENSE)。字体文件不随仓库分发，各自遵循上游许可。

</details>
