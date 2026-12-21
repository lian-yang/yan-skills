# 样例：Faro

拿一个虚构的品牌把整套流程走一遍：矢量品牌标加 App 图标。Faro 是把零散笔记收成周报的个人工具，名字取自西班牙语的“灯塔”。

这是一份流程演示，不是获奖稿。它的用处是让你看到每一步产出什么、停下来问什么、检查脚本的真实输出长什么样。

| 文件 | 是什么 |
| --- | --- |
| `BRIEF.md` | 简报。一句话、四行判断、形容词、必须成立的场景、我做的假设 |
| `concepts/` | 第一轮的三个方向。概念稿，灰度，坐标没有烘焙 |
| `concepts.png` | 概念图：三个方向并排，各带 64 / 32 / 16 px 和一张横版 |
| `build.py` | 五个主稿都从这里出：符号、App 图标用的符号、字标、横版、竖版 |
| `kit/` | 交付包。`kit/LOGO.md` 是使用规范，`kit/app-icon/` 是 App 图标资源包 |
| `kit.png` | 交付前亲眼看的那一页：浅底、深底、小尺寸、图标 |
| `shelf.png` | 货架测试：三个概念和库里的六个效率类标志并排 |
| `concepts.py`、`sheet.py`、`rebuild.sh` | 出概念图、出总览、从零重做一遍 |
| `mascot/`、`app-icon-gen/` | 另外两条来路的记录：IP 吉祥物一批六张、生图做 App 图标两轮。各自有 README、提示词原文和量出来的事实。生图是抽签，这两份重做一遍得不到同样的图 |

## 1. 简报

见 `BRIEF.md`。关键是四行判断里的误读边界：名字来自灯塔，但图案不能先被看成船或海。还有一条写明了的假设：字标用的是这台机器上的系统字体，商用前要换掉或确认授权。

## 2. 第一轮概念：灰度，三个方向

![第一轮概念](concepts.png)

三个方向只比形。每个都带一张横版，因为“符号和名字放在一起读成什么”要在这一轮就看到。停下来给用户的是这样一段话：

> 第一轮概念：三个方向，灰度，只比形不比颜色。
>
> **A 光束**：灯是一个点，一束光扫过海面。风险：16 px 时灯那个点只剩 3 px，光束糊成一团扇形；也容易被看成扇形图或放大镜。
> **B 信号**：一圈雷达扫描，中心一点是灯。风险：读成加载中的转圈；雷达、Wi-Fi 一类的图标都是这个形。
> **C 灯眼 o**：字标里的 o 就是灯，右上开口射出一束光。风险：带缺口的圆环是常见套路，要靠光束的角度和比例区别于别家。
>
> 我推荐 C：符号和字标是同一个形，favicon 和 App 图标用同一个环就够了。
>
> 你定一个方向，或者说哪个哪里不对。定了以后我再配色、做套件。

选定之前不出彩色稿，也不出交付文件。

上游的测试单（`preview_sheet.py` 出 HTML，`render_png.py` 截图）也在这一轮跑过，货架那一节存成了 `shelf.png`：

![货架测试](shelf.png)

并排看下来的话：参照都是实心、偏重的蓝色标志，C 比它们都轻、都细。这符合“安静”，也说明它在 App 列表那种小尺寸的邻居中间分量偏轻。要不要把环加粗，留给定稿人。灰度那一行里光束几乎看不见，这是后面“灯黄对比度不够”那条的另一个证据。

概念稿上跑检查脚本的结果，照实记在这里：

- A 的审计报了一条“差一点的角”（136°，离 135° 差 1°）；量测报 16 px 时最小的零件只有 3 px，就是那个点。
- A 还试过一个变体，把光束并进 f（`concepts/a-beam-f.svg`）：审计报两条边各歪了 2.6°，量测报 16 px 时多出一个洞，是塔和光之间的缝合上了。A 到此放弃。
- B 在审计里是满分。满分不等于好：它的问题是读成加载图标，脚本量不出这个，只有眼睛和用户能。
- C 审计没有问题，32 px 时一块一个洞。

## 3. 选定 C 以后，看了以后改的

选定方向不等于定稿。下面每一条都是把稿子渲染出来、亲眼看了以后改的：

1. 光束又宽又长，像放大镜的柄。收窄、变短、变陡，两条侧边落在 15° 的整数倍上（从环心量是 −75° 和 −45°），以后改比例也不用重新找角度。
2. 横版第一版的符号偏小、偏低，整体读成“o faro”。符号半径改成 80，和 f 的字身等高，环心上移到和 o 的中心齐平。
3. 符号第一版的环心不在画布中心。放回 (128, 128)，让上下留白的差只来自光束。
4. viewBox 出现了小数。画布一律向上取整。
5. App 图标第一版把青色的环放在同色的底板上，环不见了，只剩一束光。另做一份白环的主稿 `faro-app-symbol-color.svg`，只给带底板的图标用；主体从占画布 62% 放大到 64%。

## 4. 定稿

`python3 build.py` 写出五个主稿。字标里的 far 由 `scripts/wordmark.swift` 用 Avenir Next Medium 转成轮廓，o 不转，自己画成和符号同一个形。主稿里没有 transform，坐标都是算好的数。

上游的 `svg_audit.py` 在五个主稿上的输出：

| 主稿 | 结果 | 说明 |
| --- | --- | --- |
| `faro-symbol-color.svg` | 99/100，一条 INFO | 上留白 15.9、下留白 40.1。是光束伸上去造成的，环本身居中 |
| `faro-horizontal-color.svg` | 100/100，没有问题 | |
| `faro-stacked-color.svg` | 99/100，一条 INFO | 105 个锚点，超过库里四分之三的标志。字标转曲本来就这样 |
| `faro-wordmark-color.svg` | 92/100，一条 WARN | r 的字干歪了 2.6°。这是字体自己的轮廓，不改 |
| `faro-app-symbol-color.svg` | 99/100，一条 INFO | 同符号 |

## 5. 量小尺寸

下面的命令在这个目录里运行。

```
$ python3 ../../scripts/measure.py kit/faro-symbol-color.svg --sizes 16 24 32 48 64
     参照  128×128  块 1  洞 1   最小零件 88 px   最窄的洞 52 px   留白 左20 右20 上8 下20
  16 px  16×16   块 1  洞 1   最小零件 10 px   最窄的洞 6 px   留白 左3 右3 上1 下2   低于最小尺寸，只报不断
  32 px  32×32   块 1  洞 1   最小零件 22 px   最窄的洞 12 px   留白 左5 右5 上2 下5
  64 px  64×64   块 1  洞 1   最小零件 44 px   最窄的洞 26 px   留白 左10 右10 上4 下10
  ✔ 没有没通过项

$ python3 ../../scripts/measure.py kit/faro-horizontal-color.svg --sizes 32 40 48
  40 px   96×40   块 5  洞 3   最小零件 9 px   最窄的洞 5 px   留白 左5 右5 上7 下5
  ✔ 没有没通过项

$ python3 ../../scripts/measure.py kit/faro-stacked-color.svg --min 32
  32 px  32×37   块 6  洞 3   最小零件 1 px   最窄的洞 2 px   留白 左2 右2 上3 下2
  ✖ FAIL [parts-split] 32 px：多出 1 块，有细线断成了几截。
  ▲ WARN [thin] 32 px：最小的零件 1 px，最窄的洞 2 px；2 px 以下的线和缝在屏幕上留不住。
```

（中间几行略。）符号到 16 px 还是一块一个洞，所以 favicon 用同一个形就够了，没有做简化版。横版在宽 96 px 时五块笔画、三个洞都在。竖版在 32 px 宽时有笔画断开，这是量出来的失败，不是脚本的毛病：量的时候像素数说的是短边，横版的短边是高、竖版的短边是宽，同样是 32 px，竖版里的字只有横版里的三分之二大。所以竖版的最小尺寸定在宽 64 px，量的时候写 `--min 64`。三个数就是 `LOGO.md` 里最小尺寸的来历。

## 6. 导出换色变体

四个族各跑一次上游的 `export_variants.py`，命令在 `rebuild.sh` 里。符号多出 square 和 favicon 两个派生稿，以及 16 / 32 / 48 的 favicon PNG 和 `favicon.ico`。

`--web-icons` 顺带出的 Apple Touch 和 PWA 图标删掉了：没给 `--icon-bg` 时它们是白色标志压在透明底上，iOS 会把透明填成黑色。带底板的那一套由 `appicons.py` 出。

## 7. App 图标

```
$ python3 ../../scripts/appicons.py kit/app-icon --master app-symbol-1024.png --background "#0F7C80" --monochrome mono-1024.png --title Faro
资源包已生成：kit/app-icon（56 个文件），核对通过。没有验证的：Xcode 和 Gradle 构建、真机与桌面显示，见 VALIDATION.md。

$ python3 ../../scripts/measure.py kit/app-icon/web/icon-512.png --tile
     参照  512×512  块 1  洞 1   最小零件 288 px   最窄的洞 169 px   留白 左112 右112 上92 下92
  ✔ OK   [symbol-size] 底色 #0F7C80，主体占画布宽 56%、高 64%。
  ✔ 没有没通过项
```

![交付包](kit.png)

上游测试单里 16 px 那一格看着像虚线，是半透明的边缘像素被放大后的样子。把 16 px 渲染的 alpha 网格打出来看，环没有断，最细处 2 px；`faro-symbol-favicon.svg` 裁得更满，16 px 时环有 2 到 3 px。

`VALIDATION.md` 里写着安全区核对通过（安全区外 0.00%）、`favicon.ico` 三档齐全、每张 PNG 都重新解码核对过尺寸；也写着没有验证的三项：Xcode 构建、Gradle 构建、真机显示。

## 8. 核对整套

```
$ python3 ../../scripts/kitcheck.py kit --require faro-symbol faro-wordmark faro-horizontal faro-stacked
=== kit  20 个 SVG（5 族），63 张位图
  ▲ WARN [upstream:near-miss-angle] faro-wordmark-black.svg 等 4 个文件：1 straight edge(s) are 0.3–3° off a clean angle — they read as mistakes. Snap them: 92.6° (→90°) len 17.4 at (264,81). (Expected — and fine — for type set on a curve or deliberately rotated elements.)
  ✔ 另有 46 项通过，没有逐条列出

结果：有提醒
```

46 项里有：同一族的各换色版图形一致、单色版真的只有一种颜色、PNG 尺寸和文件名一致、`favicon.ico` 三档齐全、商店图标不带透明。单个文件的结构检查这里不重做，直接把上游 `svg_audit.py` 的 FAIL 和 WARN 带过来，所以那条提醒就是第 4 节里 r 的字干：四个换色版是同一张图，同一句话只说一遍。它是有意不改的，理由在 `LOGO.md`；退出码是 0。

## 9. 使用规范

`kit/LOGO.md`，从 `templates/LOGO.md` 套出来的。

## 另外两条来路

上面走的是矢量路线。同一个 Faro 还有两份生图的记录，各在自己的目录里：

- [`mascot/`](mascot/README.md)：IP 吉祥物路线。三个方向、一批六张、全部交出来，拿一张演示抠底和打成 App 图标的两种做法，末尾是“只生成一次”那一句的试跑。
- [`app-icon-gen/`](app-icon-gen/README.md)：App 图标的生图来路。扁平和渐变光感两种画法各两轮，每轮只改一个主要问题，量了尺寸梯子和遮罩下切掉多少。

生图是抽签，这两份重做一遍得不到同样的图；提示词原文在各自的 `prompts/` 里。

## 量出来了，有意不改的

灯黄 `#F2B544` 在白底上的对比度是 1.8:1，审计要 3:1。不改的理由写在 `LOGO.md` 里：光束是点睛，不是认出标志的依据，去掉它剩下的环照样认得出，黑白两个单色版就是证据。要改的话有一个具体的代价：加深的黄在青色底板上只剩 1.6:1，得准备两种黄。

## 没有验证的

- 商标检索。Faro 是常见的词，同名的软件产品很可能有。
- Xcode 构建、Gradle 构建、真机和桌面上的显示。
- 刺绣、印刷打样、招牌。
- 和真实同行的并排比较。货架测试只用 logo-design 库里 productivity-collaboration 分类的六个标志跑过，那不是 Faro 真实的同行。
- Avenir Next 的轮廓能不能用作商标。

## 重做一遍

```
./rebuild.sh
```

需要本机装了 logo-design 技能（Chrome 做渲染）、ImageMagick 7 和 Swift。它会重跑第 2 到第 8 步，把 `concepts.png`、`kit/`、`kit.png`、`shelf.png` 全部重新生成。
