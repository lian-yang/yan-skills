# 本机环境与验证记录

返回 [入口](../SKILL.md)。这里记的是 2026-12-21 在这台机器上跑出来的事实：版本、耗时、坑。换了一台机器或过了很久，先重跑一遍样例再看这里还准不准。

## 环境

| | 版本 | 备注 |
| --- | --- | --- |
| macOS | 14.3，arm64 | |
| Python | 3.15.2 | 只有标准库。没有 Pillow、numpy、cairosvg、fontTools |
| ImageMagick | 7.1.2-33 | 命令是 `magick`。`appicons.py` 靠它缩放和合成 |
| Chrome | 159 | 上游 `render_png.py` 的渲染后端，也是网页测试单的截图工具 |
| Swift | 5.10 | 只有命令行工具，没有 Xcode，没有 `actool`。也没有 Android SDK |
| Node | 24.22.2 | `npx skills` 用 |
| Codex CLI | 0.179.0（npm 装的，在 nvm 的 v24.22.2 下） | 2026-12-21 当天从 0.171.0 升上来；ChatGPT 桌面应用自带的是 0.179.0-alpha.5.1 |

没有的东西：rsvg-convert、resvg、Inkscape、potrace、vtracer。

## 耗时

| 做什么 | 多久 |
| --- | --- |
| `render_png.py` 渲染一张 1024 px | 0.5 到 1.6 秒 |
| `render_png.py` 截一张 1400 × 9000 的 HTML 测试单 | 1.4 秒 |
| `measure.py` 量三个文件（参照加三个尺寸） | 2 到 4 秒 |
| `appicons.py` 出一套 51 到 56 个文件的资源包 | 4 秒 |
| `kitcheck.py` 核对 20 个 SVG 加 63 张位图 | 0.5 秒 |
| `wordmark.swift` 转四个字母 | 0.6 秒（含 Swift 的启动编译） |
| `concept_sheet.py` 出一页概念图 | 约 2 秒 |
| 全部测试 `python3 -m unittest discover -s tests` | 约 21 秒 |
| `examples/faro/rebuild.sh` 从零重做样例（概念图到货架测试） | 约 25 秒 |
| `codex exec` 生一张图（八个进程并行时） | 56 到 85 秒 |

## 渲染

- 上游 `render_png.py` 按 cairosvg、rsvg-convert、Inkscape、Chrome、Quick Look 的顺序找后端，本机落到 Chrome。输出 8 位 RGBA。
- 不要用 ImageMagick 直接把 SVG 转位图。它内置的 MSVG 渲染器对弧线和字体不可靠。它只用来缩放、合成、写 ICO。
- ImageMagick 写 PNG 的两个坑：`-define png:color-type=3` 写出的是不带透明通道的调色板图，要透明就用 `-type PaletteAlpha`；要 16 位得加 `-define png:bit-depth=16`。
- 上游 `preview_sheet.py` 出的是 HTML。截图交给 `render_png.py <html> --width 1400 --height <够高>`，高度给大了会多出空白，给小了货架那一节会被截掉。
- `concept_sheet.py` 总会在 PNG 旁边再写一份同名 SVG。

## 字体和 CoreText

- `wordmark.swift` 用 CoreText 取字形轮廓，默认应用字体自带的字距表。关掉用 `--no-kern`（特性键是 `.kern = 0`），`--tracking` 是每个字后面加的间距。
- `--font` 可以给字体文件路径，这样不装字体也能试它的轮廓。
- 有字不在这款字体里时，系统会拿别的字体补上（Avenir Next 转“海港”，两个字都是 PingFang 补的）。脚本把退出码设成 2，文件照样写出，`problems` 里逐个说明。这份稿子不能当定稿。
- 字体自己的轮廓会带一点斜度：Avenir Next Medium 的 r，字干偏 2.6°，上游审计报 `near-miss-angle`。不改。

## 图标资源包

- `appicons.py` 要求输出目录是空的或者不存在，重做先删掉旧的。
- 主体型主稿没给 `--background` 退出 3。
- 预裁过圆角的主稿会被认出来（外框占画布 85% 以上、密度 0.92 以上）并挡下。环形主体放到 81% 不会被误伤。
- 白色的环放在品牌色的底板上才看得见；品牌色的环放在同色底板上只剩别的部分。见 `examples/faro/kit/faro-app-symbol-color.svg`。
- 本机验证不了 Xcode 和 Gradle 的构建，`VALIDATION.md` 里固定写着这一条。
- 自己给前景层（`--foreground`）时，安全区那条核对说的是“你给的前景层”，不再说“满幅画面铺在可见区里”；前景层的墨迹都在安全区里就记通过，背景层的四个角被遮罩切掉是分层的目的。

## 生图

跑法照 `~/skills/yan-ui/references/imagegen.md`，那份文件里有 2026-12-08、12-09 在 codex-cli 0.171.0 上的验证记录。

2026-12-21 写这个技能时实跑了一次，没跑起来：`codex exec` 十来秒就退出，`final.md` 是空的，标准错误里是

```
ERROR: The 'gpt-6.3-astra' model is not supported when using Codex with a ChatGPT account.
```

用桌面应用自带的 0.179.0-alpha.5.1 试，报的一样。原因是当天的 Codex 订阅到期（用户确认，当天稍晚重新订阅），不是生图链路的问题：12 月 19 日同一台机器、同一个命令行、同一个模型是跑过的。所以技能第一版写出来的时候，App 图标的生图来路和吉祥物路线都没有实跑，也没有样例；当天晚些时候两条路线都补跑了，记录在下面两段和 `examples/faro/mascot/`、`examples/faro/app-icon-gen/`。

以后再碰到这句报错：先看是不是订阅或登录的问题，再看 `codex doctor` 有没有说该升级。都不归这个技能管，告诉用户，等能用了再跑。按 `codex` 技能的规矩不自己换模型；确有必要，由用户点名。

2026-12-21 晚，用户重新订阅以后，拿 `references/app-icon.md` 第 9 节给 Faro 写的吉祥物提示词（A1）原样实跑了一张，codex-cli 0.179.0、默认模型 gpt-6.3-astra、effort low：84 秒出图，退出码 0，`mascot-a1.png` 1254 × 1254，1,064,472 字节，8 位 RGB、没有透明通道（提示词要的是纯色底，本来就不要求透明）。图和日志在 `/Users/yanglian/.zcode/workspace/draft-17b34914-d6fe-4b01-b4ef-e57d086ebfb8/mascot-verify/`。看到的画面：深青色的大圆身子从左下探出、占满画面，左边和底边被裁掉；两颗琥珀色小圆点眼睛；中间一大块钝三角的琥珀色喙；两只翅膀抱着一只带提手的琥珀色灯笼；底边露出两只琥珀色的脚；没有文字。身子和翅膀上有一点很轻的明暗。四角的底色量出来在 `#E4D3B3` 到 `#E5D3B3` 之间，提示词写的是 `#E9DBC0`，没有逐像素核对。这一次只说明链路是通的：App 图标的生图来路没有跑，吉祥物路线六张一批、定稿、抠底、`appicons.py --fit symbol` 打包都没有跑。那一张只证明链路是通的，不是样例。

同一天晚上稍后，两条生图路线各完整跑了一遍，记录在 `examples/faro/mascot/` 和 `examples/faro/app-icon-gen/`。跑出来的事实：

- **八个 `codex exec` 同时跑没有一个失败**，每个目录一份 `prompt.md`，每张 56 到 85 秒；后来补的三张 48、55 和 93 秒。codex-cli 0.179.0，默认模型 `gpt-6.3-astra`，effort low，`workspace-write`。
- **方图的原图一律是 1254 × 1254**，提示词写 1024 或 1536 都一样。吉祥物的提示词写了“保留原生尺寸”，交出来的就是原图；App 图标提示词要 1024，Codex 用 `sips` 缩成了 1024 × 1024。
- **交出来的吉祥物和各自会话目录里最后一张原图逐字节相同。** 但 A1、A2 的会话目录里各有两张原图，也就是 `codex exec` 里的 agent 自己又抽了一次；App 图标扁平第二轮的会话目录里也是两张，`final.md` 的 Method 一栏写的是 “image generation and editing, followed by ImageMagick resizing, palette normalization, and beam adjustment”，交付以前还被 ImageMagick 调了色、改了光束。另外三张 App 图标交出来的就是原图用 `sips` 缩到 1024 的，逐像素对过。这是 agent 的行为，提示词里没有要求。
- **提示词末尾写明“只生成一次、不要改图”，试了一次管用。** 拿 A1 的提示词加一句 `Generate the image exactly once. Do not regenerate, edit, crop, recolour or otherwise post-process it; resizing to the requested pixel size is the only local change allowed.`，48 秒出图，会话目录里只有一张原图，交出来的和它逐字节相同。同一份提示词抽到的是另一张图：主体从占画布 87% × 99% 变成 68% × 79%。只试了一次，见 `examples/faro/mascot/README.md` 第 6 节。
- **颜色不精确。** 要 `#0F7C80` 得到 `#07757B` 一类，要 `#E9DBC0` 得到 `#E4D5BA`；底色带一点噪点，四角差两三级；有的张底色有很轻的颗粒。
- **`measure.py --tile` 为此改了三处**：四角彼此相差不超过 8 级算同一种底色，底色取四角平均；面积不到画布万分之一的碎屑、针孔不计，行尾报“没算几处”；四角不匀时报 INFO 的 `tile-uneven`，不再报成 FAIL 的“没有墨迹”。改以前这几张图一律被判成空图。
- **PNG 只量原尺寸。** 生成的图标要知道 32 px 下还剩什么，先用 `magick <图> -resize 32x32` 另存一份再量。
- **吉祥物当图标用，两种打包都不理想**：整张当背景层会被遮罩切掉角色的一部分；抠底以后居中会露出原来的裁切边。见 `examples/faro/mascot/README.md` 第 4 节。

## 上游工具的坑

- `concept_sheet.py --lockups` 是每个概念各一张，按顺序对应。只给一张会接到第一个概念上。`--names` 不要带字母，工具自己加。`--recommend` 从 1 数起。
- `search_library.py --industry` 只认 `--list-values` 列出的值，别的会被模糊匹配到最像的那个，或者什么都查不到。
- `preview_sheet.py --refs-industry` 同理，写表里没有的值会得到零个参照，而且不报错。
- `export_variants.py --web-icons` 不带 `--icon-bg` 时，Apple Touch Icon 和 PWA 图标是白色的标志压在透明底上，iOS 会把透明填成黑色。
- 上游导出的 square、favicon 派生稿外面套了一层带 transform 的 `<g>`，还有两层 `<title>`。派生稿不参与“同一张图”的比较，不用管。
- `export_variants.py --png 1200` 给横版、竖版出的是长边 1200，不是 1200 × 1200。`kitcheck.py` 早先按正方形核对，把合法的文件报成了错，已改成按长边。

## 测试

```
cd ~/skills/yan-logo-design && python3 -m unittest discover -s tests
```

52 条，分五个文件。`test_appicons.py` 要 ImageMagick，`test_wordmark.py` 要 Swift，`test_measure.py` 和 `test_kitcheck.py` 要装了 `logo-design`；缺哪个就整组跳过或跳过依赖它的断言，不会装作通过。把 `ResourceWarning` 当错误跑也是通过的。

返回 [入口](../SKILL.md)。
