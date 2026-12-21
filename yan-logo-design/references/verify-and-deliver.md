# 验收与交付

返回 [入口](../SKILL.md)。主稿做出来以后的事：量、看、导出、核对、写使用规范、交付时怎么说。数字只认量出来的，没跑的检查写没跑。

## 1. 四道检查，各管一段

| 检查 | 管什么 | 不管什么 |
| --- | --- | --- |
| `<logo-design>/scripts/svg_audit.py` | 源文件：活文字、位图、颜色数、渐变、差一点的角、太小的细节、留白 | 缩小以后还剩什么 |
| `scripts/measure.py` | 像素：16、32、48 px 下还剩几块、几个洞、最窄的缝多宽；图标主体占底板多大 | 源文件干不干净 |
| 眼睛 | 读成什么、像什么、比不比同行轻 | 都能量，就是不说 |
| `scripts/kitcheck.py` | 整套文件之间：换色版是不是同一张图、变体齐不齐、尺寸对不对 | 单个文件画得好不好 |

前两道每次改完都跑，至少两轮；第三道每次渲染完都看；第四道交付前跑。

## 2. 量小尺寸

```bash
python3 scripts/measure.py kit/faro-symbol-color.svg --sizes 16 24 32 48 64
python3 scripts/measure.py kit/faro-horizontal-color.svg --sizes 32 40 48 --ref 512
python3 scripts/measure.py kit/faro-symbol-favicon.svg --min 16
python3 scripts/measure.py kit/app-icon/web/icon-512.png --tile
python3 scripts/measure.py app-icon/android/res/mipmap-xxxhdpi/ic_launcher_foreground.png --safe 0.611
```

- 每个文件渲染成参照图（默认 128 px）和几个小尺寸，按 alpha 抠出墨迹，数块数和洞数，再比。不是方图的按宽高比给画框，`--sizes` 说的是短边。
- PNG 只量它本来的尺寸，`--sizes`、`--ref` 对它不起作用。要看一张 PNG 缩小以后的样子，先用 `magick <图> -resize 32x32 <另存的文件>` 另存一份再量。
- `--min` 是这个文件声明最小用到的尺寸，默认 32。低于它的尺寸只报不断。
- SVG 由 `<logo-design>/scripts/render_png.py` 渲染，本机走 Chrome。位置不对用 `--renderer` 或环境变量 `LOGO_RENDER` 改。
- `--tile` 量带底板的方图：四角都不透明、彼此每个通道相差不超过 8 级，就取四角的平均当底色（生成的图底色常带一点噪点，不能要求一模一样），和底色的 RGB 差加起来超过 60 的算主体。面积不到画布万分之一的碎屑、针孔不计，只在行尾报“没算几处”。四角差得更多就不按底板量，报 INFO `tile-uneven`。
- `--safe` 量墨迹跑出安全区多少，Android 自适应图标是 66/108 ≈ 0.611。
- `--json` 给机器读，`--keep <目录>` 把各尺寸的渲染留下来。

### 怎么读

一行是一个尺寸：块几、洞几、最小的零件几像素、最窄的洞几像素、四边留白。和参照图比出来的问题单列一条：

| 级别 | 代号 | 意思 | 怎么办 |
| --- | --- | --- | --- |
| FAIL | `parts-lost` | 少了一块：零件没了，或者和邻居粘上了 | 加大零件，或加宽它和邻居的缝 |
| FAIL | `parts-split` | 多出几块：细线断成了几截 | 加粗，或者干脆去掉 |
| FAIL | `holes-lost` | 少了洞：字碗、缺口、负空间糊死了 | 把洞开大，不小于宽度的 1/32 |
| FAIL | `touches-edge` | 墨迹顶着画布边 | 加留白，或者查是不是被裁了 |
| FAIL | `outside-safe` | 安全区外还有墨迹，遮罩会切到 | 缩小主体或重排 |
| FAIL | `empty` | 图里没有墨迹 | 渲染出了问题 |
| WARN | `holes-new` | 多出了洞：该连上的地方断了 | 连接处加粗 |
| WARN | `thin` | 最小的零件或最窄的洞不到 2 px | 2 px 以下在屏幕上就是没有，加粗 |
| WARN | `symbol-size` | 图标主体占底板不在 55–70% | 用 `appicons.py --coverage` 调 |
| WARN | `circle-crop` | 圆形裁切会切掉主体 | 主体往里收 |
| INFO | `sits-low` | 上留白比下留白多 3% 以上 | 视觉中心略高于几何中心，看是不是要往上挪 |
| INFO | `tile-uneven` | 四角相差超过 8 级或者带透明，没按底板量；主体占多大、圆形裁切这两项这次没有 | 这张图不是带底板的方图（比如角色占着一个角），或者光、渐变顶到了角上。前一种不用 `--tile`；后一种 `--tile` 量不了，主体占多大去看 16、32 px 的实际样子 |
| INFO | `tile-textured` | 去掉碎屑以后还有 30 块以上：底色不是纯色（渐变、噪点、照片） | 块数和洞数说明不了什么，只看主体占多大和圆形裁切两项 |

低于声明最小尺寸的尺寸里丢了块或洞，只是 INFO，并在句尾说明。退出码 1 是有 FAIL。

### 16 px 的要求

主标自己过 32 px 是硬线。16 px 只在 favicon 真有用时才要求。样例的符号到 16 px 还是一块一个洞，所以 favicon 用同一个形；过不了的话用 `--favicon-source` 指一个简化的小尺寸稿，并在使用规范里写明。

## 3. 上游审计报什么，怎么改

```bash
python3 <logo-design>/scripts/svg_audit.py kit/faro-symbol-color.svg --bg "#FFFFFF"
```

`scripts/kitcheck.py` 把 FAIL 和 WARN 原样带进来，规则名前加 `upstream:`。这里是每一条的处理办法：

| 规则 | 级别 | 怎么改 |
| --- | --- | --- |
| `live-text` | FAIL | 用 `scripts/wordmark.swift` 转成轮廓 |
| `raster-image` | FAIL | 主稿里不放位图。要位图另存 |
| `foreign-object` | FAIL | 删掉 |
| `no-viewbox` | WARN | 加 `viewBox`，宽高取整 |
| `filter` | WARN | 滤镜烤进路径，或者换成平的形 |
| `near-miss-angle` | WARN | 落到 15° 的整数倍上。字体轮廓自带的斜度记下不改 |
| `tiny-detail` | WARN | 放大到 1/48 以上，或者合并、删掉 |
| `many-colors` | WARN | 减到三种以内，或者写出用第四种色的概念理由 |
| `gradient` | WARN | 矢量主稿不用渐变，换成平色 |
| `white-knockout` | WARN | 白色盖出来的洞换成真实的洞（`fill-rule="evenodd"`） |
| `low-contrast` | WARN | 先问这个颜色是不是认出标志的依据。是，换色；不是，把数和理由写进使用规范 |
| `no-paint` | WARN | 图里没有可见的填充，多半是画错了 |
| `overflow` | WARN | 画面超出了 `viewBox`，会被裁。加画布或缩图 |
| `complex` | WARN | 锚点比 95% 的同类标志都多，看每个点是不是都必要 |

INFO 级的（`off-centre-x/y`、`complexity`、`precision`、`no-title`、`strokes`、`style-block`、`mask`、`reversed-file`、`small-in-canvas`、`tall`、`extra-wide` 等）是提醒，自己判断。字标的锚点多、上下留白不一样，都是有原因的，在使用规范里说一句就行。

## 4. 导出变体

```bash
python3 <logo-design>/scripts/export_variants.py kit/faro-symbol-color.svg --name faro-symbol --title Faro --mono "#0F7C80" \\
    --only black white mono square favicon --web-icons --out-dir kit
python3 <logo-design>/scripts/export_variants.py kit/faro-horizontal-color.svg --name faro-horizontal --title Faro \\
    --mono "#0F7C80" --only black white mono --png 1200 --out-dir kit
```

- 主稿叫 `<族>-color.svg`，`--name` 用同一个族名，出来的就是 `<族>-black.svg`、`-white.svg`、`-mono-<hex>.svg`。
- 符号多出 `-square.svg`（头像用）和 `-favicon.svg`（裁得满，给标签页用）。横版、竖版、字标只要三个换色版加一张 PNG，PNG 名字里的数字是长边。
- `--web-icons` 顺带出的 Apple Touch Icon 和 PWA 图标，没给 `--icon-bg` 时是白色标志压在透明底上，删掉；带底板的那一套用 `scripts/appicons.py --only web`。透明的 `favicon.ico` 和 16 / 32 / 48 留着。
- 单色版是把每个颜色换掉得来的。主稿里用白色盖出来的洞，换色后会变成一块实心，所以主稿的洞要用真实的路径。
- 反白版看起来比黑版粗时，按 [矢量构建](build-vector.md) 第 4 节的数减细，另存，并在使用规范里写明。

## 5. 核对整套

```bash
python3 scripts/kitcheck.py kit --require faro-symbol faro-wordmark faro-horizontal faro-stacked
```

`--require` 列出的族必须有 color、black、white 三版。它查：

| 级别 | 代号 | 意思 |
| --- | --- | --- |
| FAIL | `svg-parse`、`upstream:parse` | 不是合法的 XML |
| FAIL | `redrawn` | 同一族的换色版图形不一样，有人重画了 |
| FAIL | `not-one-colour` | 单色版里有第二种颜色 |
| FAIL | `missing-family`、`missing-variant` | `--require` 的族或缺 color、black、white |
| FAIL | `external-ref` | `<image>` 以外的元素引用了外部文件 |
| FAIL | `font-dependency` | 内嵌了字体 |
| FAIL | `png-size`、`png-read` | 带数字的 PNG 尺寸和数字对不上，或者读不出来 |
| FAIL | `ico` | `favicon.ico` 里缺 16、32、48 哪一档 |
| FAIL | `store-alpha` | `play-store-512.png`、`icon-1024.png` 带透明像素 |
| FAIL | `play-store-size` | Play 商店图超过 1024 KB |
| WARN | `unbaked` | 有 clipPath，切开、刺绣和一部分工具处理不了 |
| WARN | `many-colours` | 彩色主稿超过三种颜色 |
| WARN | `no-guide` | 目录里没有使用说明 |
| WARN | `upstream-failed` | 上游审计没有给出结果 |
| WARN | `upstream:<规则>` | 上游审计的 WARN，照第 3 节处理 |
| INFO | `no-upstream` | 没装 `logo-design`，单个文件的结构检查没跑 |

上游同一句话在几个换色版里各报一遍时，合成一条（“某某.svg 等 4 个文件”）。退出码 1 是有 FAIL。WARN 不挡交付，但每一条都要有判断，判断写进使用规范。

## 6. 货架测试与相似检索

```bash
python3 <logo-design>/scripts/search_library.py --subject lighthouse --format paths
python3 <logo-design>/scripts/preview_sheet.py kit/faro-symbol-color.svg --refs <几个同行的 SVG> -o shelf.html
```

并排看的是“站不站得出来”和“熟不熟”。熟悉又不是自己的，就是别人的。用库里的参照跑过就写用库里的哪一类跑过；拿真实同行比过就写和谁比过；没跑就写没跑。相似检索没做，不写“不相似”。商标没查，不写“可用”。

## 7. 使用规范

照 [templates/LOGO.md](../templates/LOGO.md) 写一页，和文件放在一起（`kitcheck.py` 的 `no-guide` 查的就是它在不在）。每一格都填真的：

- **用在哪，用哪个文件**：每个场合一个文件，最小尺寸写量出来的那个数。
- **颜色**：名称、HEX、用在哪。顺带写上量出来的对比度和有意不改的取舍。
- **净空与最小尺寸**：净空取标志上一个看得见的单位（环的粗细、字干宽度、x 字高）的一倍。
- **允许的底色**：哪一种底色用哪一版。
- **不要做的事**：不拉伸、不改色、不重排、不重打字、不把横版塞进方形的位子。有专门为某个底板做的版本，写明不许混用。
- **字体**：字标用的什么字体，授权查没查。
- **没有验证的**：商标、打样、真机、构建，逐条写。

## 8. 交付

交付目录大致长这样：

```
faro/
  BRIEF.md            简报
  concepts.png        第一轮概念图
  kit/                交付包：各族主稿和换色版、favicon、LOGO.md
    app-icon/         App 图标资源包，带 FILES.json、VALIDATION.md、INTEGRATION.md
  kit.png             交付前看的那一页
```

交付时说的话按入口里的格式：做完了什么、检查过的、量出来没改的、没有验证的、文件在哪。每一句都要能对上一条真实的输出。图是生成的就说图是生成的，不说“矢量 logo”；没有 Xcode 就说没有经过构建。

返回 [入口](../SKILL.md)。
