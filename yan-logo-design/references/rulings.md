# 冲突裁决

返回 [入口](../SKILL.md)。几份参考技能对同一件事说法不一样的地方，这里定了听谁的、为什么。上游以后补上了同样的做法，就改这里，再跑一遍样例和测试。

## 1. 手写 SVG，还是生图

| 来源 | 说法 |
| --- | --- |
| `logo-design` | 用干净的几何 SVG 构建，配脚本审计、导出 |
| `design-skills/logo-design`（zstvns） | agent 手写 SVG 做不出 logo，要用生成工具加设计师 |
| `ip-as-logo` | 要顶级的生图模型，绝不退回 SVG |
| `imagegen` | logo 和 favicon 的源图用生图，出透明 PNG |

**按标志类型分路线。** 要转曲、要单色、要刺绣、要一整套换色版的品牌标，走矢量手写：它能过审计和量测，整套变体由同一张图导出，换色不重画。靠材质、光感、空间、人物的 App 图标走生图。吉祥物只走生图。越是依赖质感的方向，越不要用路径去凑。

## 2. 一张图打天下，还是小尺寸另做简化版

`logo-design` 说 16 px 过不了就做一个简化的小尺寸伴随版（`--favicon-source`）；`rampstack` 说主标是横版，方形和小尺寸回退到符号。

**主标自己过 32 px 是硬线。** 16 px 只在 favicon 真有用时才要求。主标在 16 px 丢了块或洞，就做简化伴随版，并在使用规范里写明哪个场合用哪个文件，不悄悄换。符号在 16 px 自己就过得去（量过块数和洞数不变），就不做。

## 3. 第一轮出几个

`logo-design` 是三个方向；`app-logo-design` 是每种选中的画法一张，一到三种；`ip-as-logo` 是三个方向的文字，同意后六张。不冲突，是三条路线各自的做法，照 [简报与概念](brief-and-concepts.md) 第 6 节的表。

## 4. 第一轮灰度，还是带色

`logo-design` 要求第一轮灰度，颜色会把讨论带偏。`app-logo-design` 和 `ip-as-logo` 的识别有一半靠颜色：三种语义颜色是它们方法的一部分。

**矢量路线灰度，选定形以后再配色。App 图标和吉祥物从第一张就带色**，调色板在提示词里用 hex 写死，讨论的是形和第一眼的理解，不是色值微调。

## 5. 活文字

`logo-design` 说探索期可以用 `<text>`，但要标出来，终稿不许。`rknall` 的示例里是活文字加渐变。

**探索期允许，定稿不许。** 字标用 `scripts/wordmark.swift` 转成轮廓。`rknall` 的示例不取。

## 6. 渐变

`logo-design` 的主稿不用渐变（审计报 `gradient`），因为印刷和小尺寸上变弱；`rknall` 的示例用了渐变；`app-logo-design` 把渐变光感列为六类画法之一。

**矢量主稿不用。位图的 App 图标可以用**，但要检查它在 32 px 和单色下还剩什么。

## 7. 画布、命名、坐标

- 符号 `viewBox="0 0 256 256"`，横版高 256，画布取整。和上游的脚本、库一致。
- 主稿叫 `<族名>-color.svg`，导出时 `--name <族名>`，换色版就是 `<族名>-black.svg` 这些。`scripts/kitcheck.py` 按这个约定分族。
- 主稿里没有 transform，坐标由脚本算好。上游导出的派生稿（square、favicon）带 transform，那是它的事。

## 8. 吉祥物：不看就交，还是看过再交

`ip-as-logo` 说一批是一次抽签，出的全部原样交付，不看结果去拦、去重试、去后处理。本机 `imagegen` 说没 `Read` 过的图不能交。

**两条都守。** 六张全部交，不排名、不重抽、不后处理，哪张合适由用户定。每一张都要亲眼看，然后照实说看到了什么。看是为了不交坏文件，不是为了筛。

“不重抽”还得管住 `codex exec` 里的 agent：2026-12-21 那一批有两张它自己又抽了一次，交出来的是第二张。提示词末尾写明只生成一次、不要改图（句子在 [App 图标](app-icon.md) 第 9 节），试了一次管用。出图以后数一下 `~/.codex/generated_images/<会话 id>/` 里的张数，多出来的那一张也照实告诉用户。

## 9. 吉祥物：用哪个生图模型

`ip-as-logo` 要求顶级模型（点名 GPT Image 2 等），没有就问用户，不编造结果。本机的生图是 Codex 内置的 `image_gen`，具体模型名没有公开。

**用本机 `imagegen` 的跑法**，交付时照实写“Codex 内置 `image_gen`，具体模型未公开”。它用不了的时候停下，告诉用户，不退回 SVG，也不自己换一个收费的生图服务。

## 10. 吉祥物的提示词说不说“logo”

`ip-as-logo` 说提示词里只描述画面，不说这是 logo、品牌标、App 图标。`imagegen` 的示例写的是 `mascot-logo.png`、“flat vector style”。

**吉祥物路线用 `ip-as-logo` 的提示词全文**，文件名用 `mascot-a1.png` 这种。App 图标路线可以说 app icon，`app-logo-design` 就是这么做的。

## 11. 六张怎么并行

`ip-as-logo` 说运行环境支持子代理就并行出六张。本机 `imagegen` 说 `codex exec` 不能在子代理里后台跑，完成通知送不到。

**并行可以，但每个目录一个 `codex exec`，都从主线程后台起**，或者六个目录顺序跑。提示词各自独立，不拿前一张当参考。2026-12-21 六张吉祥物加两张 App 图标八个进程同时跑过，没有一个失败，每张 56 到 85 秒。

## 12. 网页图标由谁出

`logo-design` 的 `export_variants.py --web-icons` 会顺带出 Apple Touch Icon 和 PWA 图标。没给 `--icon-bg` 时，它们是白色的标志压在透明底上，iOS 会把透明填成黑色。

**透明的 favicon 用上游的**（`favicon.ico`、16 / 32 / 48）。**带底板的 Apple Touch Icon 和 PWA 图标用 `scripts/appicons.py --only web`。** 上游那六个文件删掉，一个包里不留两套。

## 13. 自带的检查和上游重叠

`logo-design` 的 `svg_audit.py` 已经查活文字、位图、viewBox、角度、细节。本技能的 `kitcheck.py` 早先自己也查 viewBox 和 `<style>`，级别和上游还不一样。

**上游有的规则不重报。** `kitcheck.py` 把上游的 FAIL 和 WARN 原样带过来，规则名前加 `upstream:`；自己只补上游没有的：clipPath、`<image>` 以外的外部引用、内嵌字体、文件之间的比对。

## 14. 商标、相似检索、货架测试

`logo-design` 说没法保证商标可用，建议专业检索；`zstvns` 说相似检索没跑就记“未评估”，不记“通过”。

**商标只能写“已查”或“未查”。** 货架测试和相似检索跑了就写和谁比过，没跑就写没跑。不写“已清”“不侵权”“独一无二”。

## 15. 状态用词

`app-logo-design` 把“文件已生成、已接进工程、构建通过、商店通过、已发布”分开说。

**照它。** 交付时到了哪一步说哪一步。本机没有 Xcode 和 Android SDK，所以 `appicons.py` 只保证第一步。

## 16. 不取的东西

- `neonwatty/logo-designer` 的 `bypassPermissions` 和 Lineage 流程。
- `rknall/SVG Logo Designer` 的示例文件和文字（无许可证）。
- `app-logo-design` 的图片和原文（无许可证），只取方法。
- `logo-design` 库里的标志，只学不抄。

返回 [入口](../SKILL.md)。
