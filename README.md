# ~/skills

本机全部 `yan-` 前缀的 Agent 技能，一个子目录一个技能。它和 `yan-labs/yan-skills` 是两个东西：那个仓库放对外发布的 SEO 与建站技能，这里放 `yan-` 前缀的扩展和个人技能。

| 技能 | 是什么 |
| --- | --- |
| `yan-ui` | [oil-ui](https://github.com/oil-oil/oil-ui) 的个人扩展。生图走 Codex imagegen；补上 Oil UI Pro 才有的那批能力，做法是自己写的，不含 Pro 的付费内容 |
| `yan-release` | 跨仓库交付，核对远端、制品、运行版本、恢复点和线上验收，使用[交付表](yan-release/templates/release.md) |
| `yan-growth` | 串联出海、SEO、GSC、收入与投入决定，按[实验记录](yan-growth/templates/experiment.md)跨期复查 |
| `yan-metrics` | 独立技能。排查经营指标异动与报表差额，附[两期比率分解](yan-metrics/references/rates.md)和可复算样例 |
| `yan-verify` | 独立技能。建立、执行和维护可复跑的项目验收，固定等价迁移的行为基线，核对交付结论与[专项验收](yan-verify/references/acceptance.md)证据 |
| `yan-plan` | 扩展 `oil-plan`，补充可观察的验收判据、跨模块状态归属和重构对照 |
| `yan-bug-fix` | 扩展 `oil-bug-fix`，核对历史决策、失败的共同前提和性能对照 |
| `yan-govern` | 扩展 `oil-govern`，用真实旧例验证防再犯约束 |
| `yan-skill-creator` | 扩展 `oil-skill-creator`，比较可选规则的实际效果，检查组间干扰、展示顺序和[相邻技能竞争](yan-skill-creator/references/routing.md) |
| `yan-autopilot` | 扩展 `autopilot`，按当前授权与验收条件执行，记录多轮取舍与跨轮进度变化 |
| `yan-code-review` | 独立技能。审已实现的代码和 [PR 与 CI 证据](yan-code-review/references/pr-ci.md)。把 `oil-code-review` 的流程和 `code-review-skill` 的指南合成一套，用到它们和另外几个 `oil-` 技能的文件时按路径读 |
| `yan-humanize` | 独立技能。稿子写完去 AI 味：把 `write`、`oil-tone`、`lieflat-less-ai-tone` 三个已装技能的检测和规则合成一套流程，另带补查脚本 `scan.py` 和改前改后核对脚本 `diffcheck.py`。`lieflat-less-ai-tone` 只许非商业使用，登记成了可选依赖 |
| `yan-motion` | 独立技能。做带声音的视频：MotionScript 写画面，huashu-motion 的 `om sound` 写配乐，从选题、出处表、截图、方向文档到渲染和审片是一套完整流程，另带审片脚本 `review.py`、总谱检查脚本 `scorecheck.py` 和一份能渲染的 16 秒技术样片。方法取自 huashu-motion、归藏 product video skill 和 oil-motion-effect，按路径读；`ego-browser` 登记成了可选依赖 |
| `yan-feishu` | 独立技能。往飞书群发提醒、告警或结果：用群自定义机器人的 webhook 发纯文本和卡片，带签名、超长分段和按时间窗去重，发送结果分已送达、被拒、不知道三种。自带发送脚本 `feishu.py` 和一组用本地假 webhook 的测试，只用 Python 标准库，不依赖别的技能 |
| `yan-logo-design` | 独立技能。做 logo：矢量品牌标、App 图标资源包、IP 吉祥物标，从简报、三个方向的概念确认，到矢量构建、生图、小尺寸量测、打包和使用规范是一套完整流程，另带字标转曲 `wordmark.swift`、小尺寸量测 `measure.py`、图标打包 `appicons.py`、交付包核对 `kitcheck.py` 和一份能从头重做的样例 `examples/faro`（矢量这一份能重做，另附吉祥物一批六张、生图做 App 图标两轮两份生图记录，那两份重做一遍得不到同样的图）。方法取自 logo-design、app-logo-design、ip-as-logo，按路径读；`logo-design`、`ip-as-logo`、`imagegen`、`yan-ui` 登记成了依赖，`draw-ui` 是可选依赖 |
| `yan-skills` | 管理这里的技能：新建扩展，上游更新后核对，链接到各宿主，刷新全局指令里的清单，汇总[技能健康统计](yan-skills/references/health.md) |

项目验收、审查分档、排错、方案、治理与评测的部分方法参考 [pstack 0.15.51](https://github.com/cursor/plugins/tree/48669ee2546d78385e7ef9373fa389050f03b910/pstack)。本机只保留与原有流程的差异，无需安装 pstack。

## 约定

- 名字以 `yan-` 开头，不带上游的品牌前缀，不用 `ext` 后缀。`oil-ui` 的扩展叫 `yan-ui`，`rankup` 的扩展叫 `yan-rankup`。
- 技能分两种。扩展（`metadata.extends` 指向上游）只写和上游的差别，上游的东西按路径引用。独立技能自带完整的流程和文件，用到的其他已装技能登记在 `upstream.json` 的 `uses` 里，同样按路径引用、不复制。
- 扩展不改上游技能的目录。上游怎么更新都不影响这里；上游改了扩展依赖的文件或原文时，`check` 会报出来。
- 各宿主通过符号链接看到这些技能：`~/.agents/skills/<名字>`（ZCode 和 Codex 直接读）和 `~/.claude/skills/<名字>`（Claude Code 读）。
- “用到上游技能时一并读取它的扩展”写在 `~/.zcode/AGENTS.md` 和 `~/.codex/AGENTS.md` 里带标记的那一段，由 `sync` 维护，不用 hook。

## 常用命令

```bash
python3 ~/skills/yan-skills/scripts/yan.py list                              # 有哪些技能
python3 ~/skills/yan-skills/scripts/yan.py check                             # 上游更新以后跑
python3 ~/skills/yan-skills/scripts/yan.py sync                              # 新增技能以后跑
python3 ~/skills/yan-skills/scripts/yan.py new <上游名> --name yan-<名字>     # 新建一个扩展
```

写扩展的规则见 [yan-skills/SKILL.md](yan-skills/SKILL.md)。

## 方法来源

本轮个人增量参考 [Anthropic 技能](https://github.com/anthropics/skills/tree/719bc4d770751e89b8937629f83a2f87bcdef070/skills)、[Claude 插件](https://github.com/anthropics/claude-plugins-official/tree/c9308d8f85c0dd11919e9c9620743e5246980241/plugins)、[OpenAI 技能示例](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills)和 [OpenAI 插件示例](https://github.com/openai/plugins/tree/7c2121373f1000ac735b246de91e5301d6f8a565/plugins)的评测、进度、验收与分析方法。脚本为本地实现，无需安装这些仓库。

## 复跑全局路由验收

在本仓库根目录用 Python 3.9+ 运行 `python3 -B -m unittest discover -s yan-skills/tests -p test_sync.py`。需要本地文件系统支持符号链接。修改技能登记、清单生成或同步逻辑后跑这条即可复核路由。

[验收用例](yan-skills/tests/test_sync.py) 在临时家目录预置两份带旧清单的指令，依次预演、同步、仅重同步一个技能，读回两处链接与两份指令。预演无写入、每条路由只出现一次、局部同步不丢其他路由、标记外内容与权限不变才通过。另在隔离指令中分别删除和重复独立技能提示，核实只读检查能识别，重新同步后恢复。退出后自动清理。它覆盖本地同步和路由检查，依赖是否仍在由 `check` 核对，实际触发需另用新会话验证。
