---
name: yan-ui
description: "oil-ui 的个人扩展，用到 oil-ui 时一并加载，不单独替代它：生图默认走 Codex imagegen；补上免费版没有的表单与状态做法、后台布局选型、老项目改造、原型落地、DESIGN.md 沉淀、多页一致性、回改、深度打磨、精修自查脚本、卡片与特效小样等。"
metadata:
  extends: oil-ui
  upstream-tested: "0.35.2"
  version: "0.2.0"
---

# yan-ui

oil-ui 的个人扩展，不替代它。先完整读取并遵循 `~/.agents/skills/oil-ui/SKILL.md`（下称上游），再按下面的条目调整。上游正文里的 `<skill>` 仍指上游目录；这里写的 `<上游>/…` 也在上游目录里，`<扩展>` 指本文件所在的目录。条目没提到的按上游；条目和上游冲突时，以这里的条目为准。

## 替换：生图一律走 Codex imagegen

上游入口“选择范围”里读 `oiloil-image.mjs pref`、查余额、让用户选工具的那一条，连同 `<上游>/references/image-ideation.md` 和 `<上游>/references/media.md` 里对应的路由，整条换成 [生图](references/imagegen.md) 的做法：写 `prompt.md`，后台跑 `codex exec`，由 Codex 内置的 `image_gen` 出图。不读偏好，不查余额，不问工具，不耗 Oil 积分。提示词怎么写、出图以后怎么检查和还原，仍按上游。

## 追加：入口“选择范围”表的行

| 当前范围 | 怎么走 |
| --- | --- |
| 老项目：优化 UI、改流程、加新功能 | 先按上游那一行分清是哪一种，再按 [老项目](references/existing-project.md) 走对应的那一档和四步闭环 |
| 把认可的原型或设计稿实现为项目代码 | 上游那一行是底线，步骤按 [原型落地](references/prototype-to-code.md) |
| 新项目要一份 `DESIGN.md`，或者多份规范打架要整理成一份 | 上游只列冲突；做法按 [设计规范](references/design-system.md)。用户确认之前不改任何现有文档 |
| 一次交付三个以上的页面，或者五屏以上 | 写第 1 页之前，先按 [一页铺成一套](references/site-map.md) 定页面地图和共享壳层 |
| 用户看过不满意，要求回改 | 每一轮按 [回改](references/revision.md) 走 |
| 要求深度打磨、冲 9 分 | 评审那一步接 [深度打磨](references/review-loop.md) |
| 后台、工作台、控制台、编辑器 | 轻路径第 1 步的“方向”那一行写明骨架，按 [后台布局](references/workspace-layouts.md) 选 |
| 单个组件要打磨到极致；给页面加流光、点阵、流动渐变；艺术感的官网；验收小游戏 | [组件与卡片](references/component-mastery.md) · [特效](references/effects.md) · [艺术官网](references/art-landing.md) · [小游戏检查表](references/game-check.md) |

## 追加：入口“按需再读”表的行

| 出现了什么 | 读 |
| --- | --- |
| 表单、多步流程、会保存的操作、弹窗或抽屉、手机适配 | [好用](references/usability.md) |
| 自己看完截图、还没派评审；评审说像模板、有塑料感、层级不清 | [精修](references/polish.md) |
| 轻量走查报告过的障碍修完了；页面有会丢数据或者花钱的操作；三个方向要查有没有撞车 | [深度打磨](references/review-loop.md) 的对应小节 |
| 上游截图工具的 `lint` 报了加框过多、白卡墙、状态胶囊、满屏粗体，不知道怎么改 | [精修](references/polish.md) 的“先改工具报的”和“分层的顺序” |

## 追加：轻路径各步

- **第 1 步，六行。** 页面里有表单或者多种状态时，第 6 行按 [好用](references/usability.md) 把状态列全。
- **第 3 步，截图、看、改。** 上游的 `lint` 现在也报加框过多、白卡墙、状态胶囊、满屏粗体、彩底图标壳这类 AI 味硬伤，报出来的照 [精修](references/polish.md) 的“先改工具报的”改掉。`lint` 过关、亲自看图那一步，加一轮 AI 味自查，查上游工具报不出来的套路，再做减法：`node <扩展>/scripts/slop-check.mjs <页面> --out .oil-ui/<任务名>/slop`。
- **第 4 步，一轮独立评审。** 分数不到 9 分、用户又要深度打磨时，按 [深度打磨](references/review-loop.md) 继续，最多三轮。页面有会丢数据或者花钱的操作，同一轮加派风险探针。轻量走查报告过的障碍修完以后，派同路径复核。
- **第 5 步，交付。** 回改的任务附前后对比图；多页交付附跨页一致性的结果。交付说明里写明用到了本扩展的哪些部分。

## 追加：“接下来可以做”的候选

| 刚做完 | 可以多列的一条 |
| --- | --- |
| 新界面或整体改版，分数不到 9 | 深度打磨：最多再做三轮“修改、重新截图、独立评审”，每轮多一次 5 到 10 分钟的独立评审 |
| 代表页验收通过 | 沉淀 `DESIGN.md`：从这一页量出规范，会新建一个文件 |
| 页面或者组件 | 做 AI 味自查和减法：多花几分钟，会修改页面文件 |

## 本扩展自带的工具和小样

| 文件 | 用途 |
| --- | --- |
| `<扩展>/scripts/slop-check.mjs` | AI 味自查：查上游截图工具的 `lint` 不报的模板套路（胶囊眉标、紫蓝渐变首屏、假指标、通用首屏组合等），给线索和后续命令 |
| `<扩展>/scripts/tokens-audit.mjs` | 令牌审计：量出页面实际在用的字号、颜色、圆角、阴影；多页对比找漂移；`--markdown` 出 `DESIGN.md` 草稿 |
| `<扩展>/assets/effects.html` | 流光、点阵、流动渐变的做法库，每个做法带可以复制的代码 |
| `<扩展>/assets/cards.html` | 七种卡片原型和空间折展容器，带可以复制的代码 |

两个脚本需要 Node.js 22 及以上，和本机的 Chrome、Chromium 或者 Edge，和上游截图工具的要求一样。

## 上游更新以后

运行 `python3 ~/skills/yan-skills/scripts/yan.py check yan-ui`。提示上游改了本扩展引用的文件或原文时，逐条复核上面的替换和追加还成立吗。
