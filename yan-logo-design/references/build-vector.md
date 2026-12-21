# 矢量构建

返回 [入口](../SKILL.md)。这一份讲矢量品牌标从选定方向到五个主稿的过程：构造、画布、工艺数字、字标转曲、锁版、配色。写 SVG 的细节和光学校正的道理在 `<logo-design>/references/svg-construction.md` 和 `visual-techniques.md`，这里不重复，只写本技能定的做法。完整的例子是 `examples/faro/build.py`。

## 1. 定稿里不许有的东西

- transform。坐标都是算好的数，改一个半径，整套一起变。
- `<text>`、`font-family`、内嵌字体。字标是轮廓路径，哪台机器上打开都一样。
- 外部引用、内嵌位图、滤镜、`foreignObject`、clipPath。洞用真实的路径加 `fill-rule="evenodd"`，不用白色去盖。
- 小数的画布。`viewBox` 的宽高向上取整。

概念稿可以省这些事，定稿不行。`scripts/kitcheck.py` 把上游 `svg_audit.py` 的 FAIL 和 WARN 原样带过来，自己再补 clipPath、`<image>` 以外的外部引用、内嵌字体三条。

## 2. 先写构造，再写代码

动笔以前用文字写下构造：圆心在哪、半径多少、哪几条边在什么角度、基线在哪、留白多少。然后用脚本从这些数生成 SVG，不要一个点一个点地填坐标。`examples/faro/build.py` 的做法：

```python
GAP = (-75, -45)                      # 光束占的角度：两条侧边落在 15° 的整数倍上
SYMBOL = dict(r=88, r_in=51.9, r_beam=116)   # 外半径、内半径、光束伸到多远

def pt(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)
```

环、光束、字标、横版、竖版全从这几个数出来。内半径 51.9 不是随手写的：它让环的粗细和 Avenir Next 的 o 一样，字标里的 o 才能和符号是同一个形。

一个主稿一个文件，名字是 `<族名>-color.svg`：

| 主稿 | 画布 | 里头有什么 |
| --- | --- | --- |
| `faro-symbol-color.svg` | 256 × 256 | 只有符号，环心在画布中心 |
| `faro-app-symbol-color.svg` | 256 × 256 | 放在带色底板上用的符号（环改成白色） |
| `faro-wordmark-color.svg` | 宽按内容，高 204 | 只有名字，全部是轮廓 |
| `faro-horizontal-color.svg` | 613 × 256 | 符号在左，名字在右 |
| `faro-stacked-color.svg` | 401 × 467 | 符号在上，名字在下居中 |

## 3. 画布约定

- 符号用 `viewBox="0 0 256 256"`，横版高 256。上游的脚本和库都按这个来。
- 四边留白一样宽（样例是 40）。留白不一样时要有原因：样例上边只有 16，是光束伸上去造成的，环本身居中。审计会报 `off-centre-y`，这是 INFO。
- 画布取整。小数的 `viewBox` 后面加网格、量留白都麻烦。
- 每个文件带 `<title>`，根上有 `role="img"` 和 `aria-labelledby`。

## 4. 工艺数字

都是经验值，够用，不是定律。出处一栏是原文所在。

| 什么 | 多少 | 出处 |
| --- | --- | --- |
| 干净的角度 | 0°、15°、30°、45°、60°、90°。偏离 0.3–3° 的直线审计会报 `near-miss-angle` | `visual-techniques.md` §2 |
| 最窄的缝 | 不小于标志宽度的 1/32，要在 favicon 尺寸读得出的话 | `visual-techniques.md` §8 |
| 细节 | 小于标志 1/48 的子形状报 `tiny-detail`；小于 1/64 的缩小时消失 | `logo-design/SKILL.md`、`svg-construction.md` |
| 线 | 2 px 以下的线在屏幕上留不住 | `rampstack/references/application-contexts.md` |
| 过冲 | 圆的和尖的形比平边的形显得小，圆形超出 1–3%，尖角 3–6% | `visual-techniques.md` §3 |
| 横画与竖画 | 横画细 5–10% 看起来才相等 | 同上 |
| 反白版 | 白色压深底显得更粗，减细 2–5% | 同上 |
| 视觉中心 | 比几何中心略高 | 同上 |

最后三项是定稿阶段做的事，一两个锚点的事，概念阶段不用管。

## 5. 字标转曲

`scripts/wordmark.swift` 用系统的 CoreText 把一行字转成只有轮廓路径的 SVG。先看有哪些字体：

```bash
swift scripts/wordmark.swift --list avenir
```

输出是“字体家族名、各字重的 PostScript 名”。然后转：

```bash
swift scripts/wordmark.swift --font AvenirNext-Medium --text faro --cap 112 --out faro.svg --json
```

- `--font` 接家族名、PostScript 名或字体文件路径。用文件可以在不装字体的情况下试一款字体的轮廓。
- `--size` 是字号，`--cap` 是大写字母的高度。给了 `--cap` 就按这款字体的实际大写高反推字号，换字体时字高不变。
- `--tracking` 每个字后面加多少间距，`--no-kern` 关掉字体自带的字距表（默认是开的）。
- `--upper`、`--lower` 先转换大小写；`--merge` 把所有字合成一条路径；`--pad` 四周留白；`--fill` 填充色。
- `--json` 把度量打到标准输出：`width`、`height`、`baselineY`（基线的 y 坐标）、`capHeight`、`xHeight`、`capLineY`、`xLineY`、`problems`。

文件里每个字是一条 `<path id="g0-f">`，包在 `<g id="wordmark">` 里。路径只有 M、L、Q、C、Z，坐标是绝对值，可以按需整体平移。

退出码：0 正常；2 是有字不在这款字体里，系统拿别的字体补了（比如拿 Avenir Next 转“海港”，两个字都是 PingFang 补的），文件照样写出，`problems` 里逐个说明，但这份稿子不能当定稿；1 是参数错。

### 字标怎么锁版

样例里 far 用脚本转，o 不转，自己画成和符号同一个形。锁版的几个数都写进 `build.py`：

- o 的外框是 102 × 100，按高度取半径。
- far 的右边缘到 o 的左边缘是 248，这是原字距表里留的空。
- 横版里符号的半径是 80，和 f 的字身等高；环心的 y 和 o 的中心齐平，基线落在 202。

换一款字体，这些数要重新量。量的是转曲报告里的 `baselineY`、`capHeight`、`xHeight`，不是拿眼睛估。

### 字体授权

系统自带的字体，轮廓能不能拿来当商标，各不相同。样例用的 Avenir Next 没有查过，`LOGO.md` 里写明了。每次都要写明用的是哪款字体、有没有查过授权。

## 6. 配色

- 先黑后彩。形定了再上色，一到两种，有概念上的理由才用第三种。
- 主稿不用渐变。渐变在印刷和小尺寸上变弱，审计会报 `gradient`。要光感、要材质的方向走生图，见 [App 图标与吉祥物](app-icon.md)。
- 对比度用审计量，带上底色：

```bash
python3 <logo-design>/scripts/svg_audit.py kit/faro-symbol-color.svg --bg "#FFFFFF"
```

它按 3:1（标志的部件）、4.5:1（小字）报 `low-contrast`。报了先问一句：这个颜色是不是认出标志的依据？是，就换色。不是，只是点睛，可以不改，但要把量出来的数和理由写进使用规范。样例里灯黄在白底上 1.8:1，就是按后一种处理的。

- 单色版、反白版由上游导出，不自己重画。反白版嫌粗时按第 4 节的数减细，另存一个文件，在使用规范里写明什么时候用它。

## 7. 横版与竖版

- 横版：符号在左，名字在右。符号比名字里的字大一点，读起来才不会变成“名字前头多了个字母”。
- 竖版：符号在上，名字在下居中。给方形和窄的版位用。
- 相对大小和间距写死在生成脚本里。光学对齐靠看：渲染出来，眯眼看，偏了就调那一个数。

## 8. 每次改完

```bash
python3 <logo-design>/scripts/svg_audit.py kit/faro-symbol-color.svg kit/faro-horizontal-color.svg
python3 scripts/measure.py kit/faro-horizontal-color.svg --sizes 32 40 48 --ref 512
python3 <logo-design>/scripts/render_png.py kit/faro-horizontal-color.svg --width 1200 --height 501 -o look.png
```

审计、量测、渲染，然后看图。至少两轮。上游报的每一条怎么处理，见 [验收与交付](verify-and-deliver.md)里的对照表。

返回 [入口](../SKILL.md)。
