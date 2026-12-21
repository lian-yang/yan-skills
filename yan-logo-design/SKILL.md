---
name: yan-logo-design
description: "要做 logo 时使用：品牌标、图形标、字标、横版竖版、favicon、App 图标（Android、iOS、网页的资源包）、IP 吉祥物标，用户说做 logo、设计标志、出个图标、弄个品牌形象、字标转曲、导出单色版，或要给已有的 logo 量小尺寸、打图标包、核对交付包。从简报、三个方向的概念确认，到矢量构建、生图、量测、打包和使用规范是一套完整流程，自带字标转曲、小尺寸量测、图标打包、交付包核对四个脚本；矢量工艺和导出用已装的 logo-design，吉祥物的复杂度预算取自 ip-as-logo，按路径读。"
metadata:
  version: "0.1.0"
---

# yan-logo-design

做一个 logo，从“它是给谁用的”到“交付包里每个文件都对得上”。它是一套完整的流程，不依附哪一个技能：简报、概念、确认点、构建、量测、打包、使用规范都在这里。矢量路线的工艺标准、参考库和导出脚本用已装的 `logo-design`；App 图标的做法取自 `app-logo-design` 的方法；IP 吉祥物的复杂度预算和提示词骨架用已装的 `ip-as-logo`；生图走本机的 `imagegen`。用到别人家的文件一律按路径读，不复制内容，出处见 [来源](references/sources.md)。

占位写法：`<skill>` 是本技能目录，`<logo-design>` 是 `~/.agents/skills/logo-design`，`<ip-as-logo>` 是 `~/.agents/skills/ip-as-logo`，`<imagegen>` 是 `~/.agents/skills/imagegen`。`logo-design` 和 `ip-as-logo` 没装时先装：

```bash
npx skills add kaankiziltug/logo-design-skill --skill logo-design -g -y
npx skills add s1dashu/ip-as-logo-skill --skill ip-as-logo -g -y
```

下文的路径都相对于 `<skill>`。完整走一遍的样子：矢量路线加图标包是 [examples/faro](examples/faro/README.md)，两条生图路线的实跑记录是 [IP 吉祥物](examples/faro/mascot/README.md)和 [App 图标](examples/faro/app-icon-gen/README.md)。

## 什么时候用

- 用户要做 logo、标志、字标、图形标、横版竖版，或给已有的标志导出单色版、反白版、favicon。
- 用户要做 App 图标：Android、iOS 的资源包，或装到桌面的网页图标。用户嘴上说“logo”，要的其实是带人物或场景的 App 图标时，也从这里进。
- 用户要一个当标志用的角色形象（IP 吉祥物）。
- 用户要给已有的 logo 量小尺寸还剩什么，或者核对一个交付包是不是一套。
- 用户点名 yan-logo-design。

不从这里进：界面里成套的操作图标（用 `oil-icon`）；整页的界面设计（用 `draw-ui`）；只要一张插画、一张配图（用 `imagegen`）；商标检索和注册，这里只能提醒。

## 八条原则

1. **先写清它要在哪里成立，再动笔。** 浏览器标签页 16 px、圆形头像、单色刺绣、Android 主题图标……列进简报，后面每一步都拿它验。
2. **第一眼读成什么，比它解释了什么重要。** 标志是认人的记号。每个方向都写得出四行判断：第一理解、第一感受、品牌主张、误读边界。
3. **先比形，再比色。** 第一轮概念用灰度，用户选定方向以前不出彩色稿，也不出交付文件。
4. **每一稿都渲染出来亲眼看。** 脚本量的是工艺。“读成加载中的转圈”“像放大镜的柄”只有眼睛看得出。看到了就照实说。
5. **小尺寸靠量，不靠感觉。** 16、32、48 px 下还剩几块、几个洞、最窄的缝多宽，量出来再定最小尺寸。
6. **定稿是一个锁住的整体。** 主稿没有 transform、没有 `<text>`、不引外部文件；同一族的换色版是同一张图；改一个数，整套一起变。
7. **生图是一次抽签。** 出的每张都给用户看，不自动重试、不后处理、不替用户筛。看没看过、跑没跑成，照实说。
8. **没做的检查写“没做”。** 商标、相似检索、真机显示、刺绣打样，没查就是没查，不写“通过”。

## 按任务选路线

| 用户要的 | 路线 | 主稿是什么 | 读哪份 |
| --- | --- | --- | --- |
| 品牌标：符号、字标、横版、竖版、单色版、favicon | 矢量品牌标 | 手写并锁版的 SVG | [矢量构建](references/build-vector.md) |
| App 图标，或用已有符号出图标资源包 | App 图标 | 一张不小于 1024 px 的方形主稿；符号渲染或生图 | [App 图标与吉祥物](references/app-icon.md) |
| 角色形象当标志 | IP 吉祥物标 | 生图出的 1:1 方图 | [App 图标与吉祥物](references/app-icon.md) |
| 已有 logo 要变体、图标包、核对 | 资产导出 | 现有的 SVG 或 PNG | [验收与交付](references/verify-and-deliver.md) |
| 评一个已有的 logo | — | — | `<logo-design>/references/critique.md`，本技能只帮着量 |

几样都要就先做品牌标，App 图标用同一套符号。三条路线的做法在几份参考里打架的地方，裁决见 [rulings](references/rulings.md)。

## 流程

### 1. 写简报

照 [templates/BRIEF.md](templates/BRIEF.md) 写：一句话、四行判断、形容词和不要的感觉、品类长什么样、必须在哪里成立、我做的假设。用户赶时间就最多问五个问题，或者不问、把假设写出来直接往下走。问什么、怎么查品类，见 [简报与概念](references/brief-and-concepts.md)。

### 2. 出第一轮概念，停在确认点

- 矢量路线：三个方向，灰度，各带一张横版，用 `<logo-design>/scripts/concept_sheet.py` 排成一页。
- App 图标路线：先定四行判断和视觉命题，给用户看六类画法的真实小图，选 1–3 种，每种生一张。
- 吉祥物路线：先用文字提三个方向，格式是 `<主体> — <产品关联> — <轮廓>`。

每个方向一句话加一句风险，给自己的推荐，然后停下来等用户选。消息怎么写、哪些情况可以不停，见 [简报与概念](references/brief-and-concepts.md)。

### 3. 做主稿

- 矢量：先写构造（圆心、半径、角度、基线），用脚本从这些数生成 SVG；字标用 `scripts/wordmark.swift` 转成轮廓。见 [矢量构建](references/build-vector.md)。
- App 图标：每轮只改一个主要问题，做过第一判断测试才算定稿。见 [App 图标与吉祥物](references/app-icon.md)。
- 吉祥物：用户同意方向后一批出六张，全部给用户看。

### 4. 量小尺寸，亲眼看

```bash
python3 scripts/measure.py examples/faro/kit/faro-symbol-color.svg --sizes 16 32 48
```

它把稿子渲染成真实的小尺寸，数还剩几块、几个洞，和 128 px 的参照比。带底板的图标加 `--tile`。然后渲染、看、改，至少两轮。怎么读结果见 [验收与交付](references/verify-and-deliver.md)。

### 5. 导出，打包

```bash
python3 <logo-design>/scripts/export_variants.py examples/faro/kit/faro-symbol-color.svg --name faro-symbol --mono "#0F7C80" \
    --only black white mono square favicon --web-icons --out-dir /tmp/kit
python3 <logo-design>/scripts/render_png.py examples/faro/kit/faro-app-symbol-color.svg --size 1024 -o /tmp/icon-1024.png
python3 <logo-design>/scripts/render_png.py examples/faro/kit/faro-symbol-black.svg --size 1024 -o /tmp/mono-1024.png
python3 scripts/appicons.py /tmp/app-icon --master /tmp/icon-1024.png --background "#0F7C80" --monochrome /tmp/mono-1024.png --title Faro
```

第一条出 black、white、mono、square、favicon 和各尺寸 PNG；中间两条把符号渲染成 1024 的主稿和单色层；最后一条出 Android、iOS、网页三套图标并逐项核对。变体怎么命名、`--web-icons` 的坑、图标包怎么接进工程，见 [验收与交付](references/verify-and-deliver.md)。

### 6. 核对整套

```bash
python3 scripts/kitcheck.py examples/faro/kit --require faro-symbol faro-wordmark faro-horizontal
```

查的是文件之间的事：换色版是不是同一张图、单色版是不是真的只有一种颜色、该有的变体在不在、PNG 的尺寸和文件名对不对得上。有 FAIL 就修到没有；WARN 是要人判断的，判断结果写进使用规范。

### 7. 写使用规范，交付

照 [templates/LOGO.md](templates/LOGO.md) 写一页：用在哪用哪个文件、颜色、净空与最小尺寸、允许的底色、不要做的事、没有验证的。然后按下面的格式说清楚。

## 交付时说什么

```
<总览图的路径>

做完了：<一句>。
检查过的：<svg_audit、measure、appicons、kitcheck 各一句结论>。
量出来没改的：<取舍和理由>。
没有验证的：<商标、真机、打样……>
文件在 <目录>。App 图标怎么接见 app-icon/INTEGRATION.md，日常怎么用见 LOGO.md。
```

“文件已生成”“已接进工程”“构建通过”“商店通过”“已发布”是五个状态，到了哪一步说哪一步。

## 自带的文件

| 文件 | 做什么 | 需要 |
| --- | --- | --- |
| `scripts/wordmark.swift` | 把一行字转成只有轮廓路径的 SVG，报字宽、基线、x 字高 | Swift（本机验证的是 5.10），系统字体 |
| `scripts/measure.py` | 渲染成小尺寸，数块、洞、缝，报主体占比和安全区 | `<logo-design>/scripts/render_png.py`，Chrome |
| `scripts/appicons.py` | 从一张主稿出 Android、iOS、网页图标资源包并核对 | ImageMagick 7（`magick`） |
| `scripts/kitcheck.py` | 核对整个交付包 | 上两项；`<logo-design>/scripts/svg_audit.py` |
| `scripts/pngio.py` | 上面三个脚本共用的 PNG 读写，只用标准库 | — |
| `templates/BRIEF.md`、`LOGO.md`、`prompt.md` | 简报、使用规范、生图提示词的骨架 | — |
| `examples/faro/` | 矢量路线加 App 图标包的完整样例，`./rebuild.sh` 能重做一遍；`mascot/` 是六张吉祥物一批的记录，`app-icon-gen/` 是生图做 App 图标两轮的记录。生图是抽签，这两份重做一遍得不到同样的图 | 上面全部加 Swift |
| `tests/` | 四个脚本和 Swift 脚本的回归测试 | `python3 -m unittest discover -s tests` |

## 已知的局限

- **商标和相似检索做不了。** 只能提醒用户去查，并在使用规范里写“未查”。
- **Xcode、Gradle 的构建验证做不了就写做不了。** 本机没有 Xcode 和 Android SDK 时，`Contents.json` 和自适应图标只是按通用格式写的。
- **生图是一次抽签，`codex exec` 里的 agent 会自己再抽或者改图。** 2026-12-21 的一批里，六张吉祥物有两张的会话各出了两张原图；一张 App 图标的会话里也是两张，交付以前还被它本地调过色、改过图形。要纯粹的原图，去 `~/.codex/generated_images/<会话 id>/` 取：那六张吉祥物交出来的文件和各自会话里最后一张原图逐字节相同，App 图标则是缩过尺寸的。不想让它动，就在提示词末尾写明只生成一次、不要改图（句子在 `references/app-icon.md` 第 9 节）：2026-12-21 试了一次，那一次会话里只有一张原图，交出来的和它逐字节相同。只试了一次，出图以后还是数一下会话目录里的张数。
- **生成的颜色不是精确的色值。** 要 `#E9DBC0` 得到 `#E4D5BA`，底色还带一点噪点。要严格的色板，回来用矢量重画。
- **手写 SVG 的工艺有上限。** 越是依赖质感、光感、空间的方向，越该走生图，不要硬用路径去凑。
- 生图出来的是位图。它不能自动变成可编辑的矢量，描摹（potrace、vtracer）的效果没有验证过，本机也没装。

## 衔接表

用到别人家的文件时按路径读，不复制。

| 要做的事 | 读哪个 |
| --- | --- |
| 选标志类型、词图、简报问题 | `<logo-design>/references/mark-types.md`、`discovery-brief.md` |
| 看品类长什么样、找同一题材的已有标志 | `<logo-design>/scripts/search_library.py --industry <行业> --summary`、`--subject <东西>` |
| 光学校正、负空间、干净角度 | `<logo-design>/references/visual-techniques.md` |
| 写干净的 SVG | `<logo-design>/references/svg-construction.md` |
| 配色、字体与锁版 | `<logo-design>/references/color.md`、`typography.md` |
| 完整的测试清单、给客户的演示 | `<logo-design>/references/testing-checklist.md`、`presentation-delivery.md`、`scripts/presentation_board.py` |
| 改版、评审 | `<logo-design>/references/redesign.md`、`critique.md` |
| 上游脚本报了什么、怎么改 | [验收与交付](references/verify-and-deliver.md)里的对照表 |
| 吉祥物的复杂度预算、提示词全文 | `<ip-as-logo>/SKILL.md` |
| 生图提示词的六样、三道验收、抠底和压缩 | `<imagegen>/SKILL.md` |
| 本机怎么跑 `codex exec`、透明图怎么验 | `~/skills/yan-ui/references/imagegen.md` |
| 把做好的标志放进页面 | `~/.agents/skills/draw-ui/references/reference-assets.md` |

## 上游更新以后

```bash
python3 ~/skills/yan-skills/scripts/yan.py check yan-logo-design
```

它核对本技能登记的依赖文件和原文还在不在、版本变没变。报了提醒，就对照新版改本技能里引用它的条目，然后重跑样例和测试：

```bash
cd ~/skills/yan-logo-design/examples/faro && ./rebuild.sh
cd ~/skills/yan-logo-design && python3 -m unittest discover -s tests
```
