# 来源

返回 [入口](../SKILL.md)。本技能的方法从哪来、各取了什么、没取什么、许可证是什么。记录的版本是 2026-12-21 读到的。

## 公开的技能

| 来源 | 版本 | 许可证 | 取了什么 | 没取什么 |
| --- | --- | --- | --- | --- |
| [kaankiziltug/logo-design-skill](https://github.com/kaankiziltug/logo-design-skill) 的 `logo-design` | 9e92d67，2026-12-07 | MIT | 七阶段流程和概念确认点；先黑后彩、256 网格、活文字不许进定稿；工艺数字（角度、过冲、横画、反白、最小缝）；脚本 `svg_audit.py`、`render_png.py`、`export_variants.py`、`concept_sheet.py`、`preview_sheet.py`、`presentation_board.py`、`search_library.py`，按路径调用；14 份参考文件，按路径读 | 库里 1,400 多个标志，只学不抄 |
| [simple0926/app-logo-design](https://github.com/simple0926/app-logo-design) | 67cce89，2026-11-24 | 没有选许可证 | 方法：品牌标、App 图标、界面图标之分；四行判断；视觉命题和母题替换检查；六类画法看真实小图选 1–3 种；提示词八槽；第一判断测试；每轮只改一个主要问题；“有进步”不等于定稿；定稿后打 Android、iOS 两套资源；五种状态分开说 | 原文、`assets/` 里的参考小图和图集。它的 THIRD_PARTY_NOTICES 写明没有仓库级许可证，参考图的二次分发许可也没有核验 |
| [s1dashu/ip-as-logo-skill](https://github.com/s1dashu/ip-as-logo-skill) 的 `ip-as-logo` | 6e808f3，2026-11-06 | MIT | 整套方法：三个方向一行一个、同意后一批六张；复杂度预算；三种语义颜色；左下探出 85–95%；提示词骨架全文。已安装，按路径读 | 和本机规矩冲突的两处（不看就交、要顶级模型），裁决见 [rulings](rulings.md) |
| rampstack/claude-skills 的 `logo-design` | 9d281db，2026-11-15 | MIT | 五种标志结构；使用场景的纪律（16 px 的 favicon、28 px 的图标、刺绣、单色、反白、招牌、头像）；2 px 以下的线留不住；客户交付包的清单 | 它的分类术语和交付包格式 |
| zstvns/design-skills 的 `logo-design` | f873aab，2026-12-17，v1.14.0 | MIT | 简单、合适、独特三项各有语境、一项不过整体不过；货架测试和相似检索没跑就记“未评估”；logo 作为一个锁住的整体交付（一族文件、字标转曲、颜色固定） | “手写 SVG 做不出 logo”的断言，裁决见 [rulings](rulings.md) 第 1 条 |
| neonwatty/logo-designer-skill | 589b412，2026-11-28 | MIT | 先读仓库和网址再问；预览里明暗切换；favicon 的尺寸条 | `bypassPermissions` 和 Lineage 流程 |
| rknall/claude-skills 的 `SVG Logo Designer` | ca7fbd0，2025-10-20 | 没有 LICENSE 文件，2025 年 10 月以后没有更新 | 只读，判断不值得取（示例用活文字和渐变） | 全部 |
| podo/design-agent-skills | 3da90b3，2026-12-07 | MIT | 一个目录存根，指向上面 neonwatty 的那个，没有独立内容 | — |

rampstack 的地址是 [github.com/rampstackco/claude-skills](https://github.com/rampstackco/claude-skills)，zstvns 的是 [github.com/zstvns/design-skills](https://github.com/zstvns/design-skills)，neonwatty 的是 [github.com/neonwatty/logo-designer-skill](https://github.com/neonwatty/logo-designer-skill)，podo 的是 [github.com/podo/design-agent-skills](https://github.com/podo/design-agent-skills)。

## 本机已有的技能

| 技能 | 位置 | 取了什么 |
| --- | --- | --- |
| `imagegen` | `~/.agents/skills/imagegen` | 提示词必含的六样、No text 那一句、透明图的写法和验法、三道验收、`magick` 抠底命令、压缩办法 |
| `yan-ui` | `~/skills/yan-ui` | `references/imagegen.md` 里本机验证过的 `codex exec` 跑法 |
| `draw-ui` | `~/.agents/skills/draw-ui` | `references/reference-assets.md`：品牌标优先用原始 SVG，生成的 PNG 和包了位图的 SVG 不能说成矢量 |
| `codex` | `~/.agents/skills/codex` | 不传 `-m`，用默认模型；不自己静默换模型 |
| ZCode 的 `design` 插件 | `~/.zcode/cli/plugins/cache/zcode-plugins-official/design/0.8.0/skills/design` | `references/image.md` 里的一句：生图出的 logo 是位图概念稿，不承诺矢量，也不承诺可注册 |

没有取的：`ui` 技能里的 `brand-asset-protocol.md`（找品牌真实 logo 的渠道，和做 logo 无关）；`oil-icon`（成套的界面图标，不是单个 logo）。

## 平台规范里的数字

Android 自适应图标的 108 / 72 / 66 dp、iOS 资产目录的尺寸表，是按两家的通用规范写的，没有在写这个技能的那天对着官方文档逐条核对，也没有经过 `actool` 或 Gradle。第一次真要上线时核对一遍，见 [本机环境](engine-notes.md)。

## 样例里的东西

`examples/faro/` 是虚构的品牌，颜色、名字、图案都是为样例编的。字标用的 Avenir Next 是 macOS 自带的字体，授权没有查过。
