# 来源

主入口：[SKILL.md](../SKILL.md)。本技能是一套独立的流程：画面用 MotionScript（`mos`），声音用 huashu-motion 的 `om sound`。它用到三个已装技能的文件，按路径读，不复制内容。占位写法：`<huashu-motion>` 是 `~/.zcode/skills/huashu-motion`，`<guizang>` 是 `~/.zcode/skills/guizang-product-video-skill`，`<oil-motion-effect>` 是 `~/.agents/skills/oil-motion-effect`，`<ego-browser>` 是 `~/.agents/skills/ego-browser`。

## 取自哪一处

| 本技能里的做法 | 出处 |
| --- | --- |
| 先有方向，再写代码；`DIRECTION.md` 的章节；“因为产品有 X，所以用 Y”的专属手法 | `<guizang>/SKILL.md`、`<guizang>/references/direction.md` |
| 首帧就是完整画面 | `<guizang>/SKILL.md` |
| 授权与真实验收：自动检查只证明结构一致，没试听就如实说明 | `<guizang>/SKILL.md`、`<guizang>/references/audio-and-qa.md` |
| 先估阅读和演示时间，再贴合音乐节拍；中文每秒 6–9 个字是预警线 | `<guizang>/references/story-and-copy.md` |
| 2 fps 联系表、每个转场的 10 fps 条带、信息密集镜头的全尺寸帧 | `<guizang>/SKILL.md`、`<guizang>/references/review.md` |
| 指标全过、画面也可能挤；静帧检查不能替代看节奏 | `<guizang>/references/case-study.md` |
| 上屏的每句话指向一张真实的截图、录像或页面；缺口就标缺口；出处表 | `<huashu-motion>/references/director.md`、`craft.md`、`verification.md` |
| 能量曲线、3 秒内钩住、每两小节要有新东西、落版至少停 1.5 秒 | `<huashu-motion>/references/rhythm.md` |
| 音效落在到位的那一帧；拉伸超过 8% 是长度写错了 | `<huashu-motion>/SKILL.md`、`<huashu-motion>/references/sound.md` |
| 入场减速、退场更短；只修真实缺陷 | `<oil-motion-effect>/references/feel.md`、`<oil-motion-effect>/SKILL.md` |
| 截真实页面 | `<ego-browser>/SKILL.md` |

## 本技能自己试出来的

- [引擎笔记](engine-notes.md) 里 MotionScript 0.1.2 的九个坑，和 om 0.1.1 把总谱排到时间线上的规则。
- `scripts/scorecheck.py`。`om sound` 不检查每小节是否凑满拍数，上游文档里没有这句；2026-12-10 那支片子的首版就错在这里。`--engine` 让引擎自己的解析器读一遍，这个办法也是那次以后才有的。
- [审片](review.md)里的三条盲区：`om qa` 把阅读停留报成静止；`sync` 看不出匹配切口；`sync` 在同步点上量到的是音效，不是某一个声部。
- [十三条规则](craft.md)里冲镜长度、匹配切口的总缩放、到场页面不空白这三条，和每条的量法。
- `scripts/review.py`、`templates/` 和两套测试。

## 只读方法、没有用的

- 归藏技能的起步工程、默认样式、音频素材和 `check_delivery.py`。它的片子用 React 组件、GSAP 和 HyperFrames 出画，本技能用 MotionScript。
- huashu-motion 自己的渲染（`om render`）、工作室和模板。本技能只用它的 `om sound`、`om qa`、`om doctor` 和文档。
- oil-motion-effect 的脚本。它是给网页和 App 界面做动效的，这里只借它对手感和曲线的结论。

## 许可

- huashu-motion 是 MIT。
- 归藏的技能整体是 AGPL-3.0，其中改编自 CodePilot 的组件和样式仍是 BUSL-1.1。本技能只读它的方法，没有复制它的文字、起步工程、样式和音频素材。要把它自带的起步工程、组件样式或音频素材直接放进片子或工程，先按它的许可核对。
- MotionScript、oil-motion-effect（MIT）和 ego-browser 的许可以它们各自的项目为准。
