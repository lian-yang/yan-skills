# 来源与取舍

返回 [入口](../SKILL.md)。本技能的做法从哪来，哪些看了没要，为什么。

## 怎么用的

调研做于 2026-12-09，用 agent-reach 技能读公开的仓库和网页，只读。下面每一项都在原文里核对过。文字全部用中文重写，按本技能的流程重新组织，没有整段照搬。要复核，按地址去读原文。

## 两个上游

它们是基础，按路径引用，不复制：

| 上游 | 地址 | 许可证 | 取了什么 |
| --- | --- | --- | --- |
| `oil-code-review` v0.5.2 | [oil-oil/oil-dev-skills](https://github.com/oil-oil/oil-dev-skills)（`skills/oil-code-review`） | MIT | 流程的骨架：按风险分档；用脚本采集真实的改动范围；沿用 `PASS` 和 `NEEDS_CHANGES`，另加 `INCOMPLETE` 表示审查未完成；Must Fix 和 Should Fix 两级；读 `oil-dev` 开发约定里的高风险目录和禁改目录；坏测试的清单；修完复审，同一条两轮不过就止损；规则沉淀的严进常删 |
| `code-review-skill` | [awesome-skills/code-review-skill](https://github.com/awesome-skills/code-review-skill) | MIT | 24 份语言和框架指南、11 个横切主题的指南，见 [语言指南索引](language-guides.md)；改动超过 400 行建议拆开；评审者要避免的做法：走过场、抠小事、顺手加需求、追求完美；作者要避免的做法：不回应意见就改 |

## v0.6.0 增补

2026-12-26 核对 [alibaba/open-code-review 4280894](https://github.com/alibaba/open-code-review/tree/428089487c36fb6a6212076958ef53b389d25ff9)（Apache-2.0）。参考委托模式的范围与覆盖清单、行为变化说明，以及源码中的文件关联、位置校验、会话比较。这里用 Python 标准库和本机已有依赖实现，复验要求另加人工证据，不安装 OCR、不调用其他模型。评测用本地缩减案例和合成样例。

## 调研来的做法

| 来源 | 许可证 | 取了什么，落在哪里 |
| --- | --- | --- |
| [Matt Pocock 的 `code-review`](https://github.com/mattpocock/skills) | MIT | 评审分两条轴：合不合仓库的书面标准，合不合需求原文。两条轴各派一个子 Agent，结果并排报，不合成一张清单。坏味道基线是判断题，仓库的约定优先。linter 管的不报。落在 [两条轴](standards-and-spec.md) 全篇 |
| [`pre-pr-review`](https://github.com/kenchris/review-loop) | Apache-2.0 | 机械扫描和设计通读分开做；每条命中先当成问题，说得出为什么不是才算过；读整个函数和调用方，不略读；管边界的代码要攻击它；报之前先验证，写不出具体失败的不报；一条问题写明是什么、怎么坏、怎么改；过三遍就停；修的是一类问题，不是一行；同一类问题出现两次，就做成检查。落在 [视角清单](lenses.md)、[验证与输出](verify-and-report.md)、`scripts/sweeps.py` 和入口的“规则沉淀” |
| 官方 [`code-review` 插件](https://github.com/anthropics/claude-plugins-official)（`plugins/code-review`） | Apache-2.0 | 只报高信号的发现；核实过的才往外报；有一份“这些不算问题”的清单；一个问题只报一条。落在 [验证与输出](verify-and-report.md) 的“七种该撤的理由” |
| [SecPriv](https://github.com/facebookresearch/secpriv-skill) | MIT | 找的人和核实的人分开，核实阶段按固定的规则撤掉不成立的条目；信任边界的分法：请求字段不可信，库里的值、缓存、配置半可信，环境变量和编译期常量可信；个人数据单列一条，看保留期限、收集范围和用途。落在 [视角清单](lenses.md) 的“安全与隐私”和入口第 5 步 |
| [`code-review-gate`](https://github.com/kyy-logs/code-review-gate-skill) | MIT | 结论只属于审过的那个版本，代码再变，结论作废；没核实的不计入结论；有验收标准时逐条对照。落在入口第 1 步和第 7 步、[验证与输出](verify-and-report.md) 的“未能确认”、[两条轴](standards-and-spec.md) 的意图轴 |
| [`omc-review`](https://github.com/Yeachan-Heo/oh-my-claudecode) | MIT | 报之前先验证，复现不了的是噪音；没有问题是合法的结论；严重度照实标，不凑数；报告里写明查了什么、哪里是干净的、哪里没法判断；评审者不和作者是同一段上下文。落在入口的“独立评审者怎么派”和输出模板的“查了什么” |
| Superpowers 的 [`requesting-code-review`](https://github.com/obra/superpowers) 和 `receiving-code-review` | MIT | 评审者拿整理好的材料，不拿整段会话；早审、常审；收到意见先核实再改，不认同的拿技术理由说，不做表演式的认同；评审者要求加没人用的功能时可以顶回去。落在“独立评审者怎么派”的材料清单和入口第 7 步 |
| [Google 的代码评审规范](https://google.github.io/eng-practices/) | CC BY 3.0 | 评审是为了让代码库的健康度变好，变好了就放行，哪怕不完美；技术事实和数据的分量高于个人偏好；评语针对代码，不针对写代码的人；小问题标明是小问题；被分配到的每一行都要看，也要看上下文；测试要在代码坏掉时失败；文档缺了要提。落在入口原则一、[验证与输出](verify-and-report.md) 的严重度表和“怎么写评语”、[视角清单](lenses.md) 的“声称要属实”和“测试” |
| [Conventional Comments](https://conventionalcomments.org/) | 未查到许可证 | 阻塞和不阻塞分开写；夸奖单独成一类；建议、疑问、说明各有各的写法。落在 [验证与输出](verify-and-report.md) 的严重度表 |

[验证与输出](verify-and-report.md) 里的“七种该撤的理由”是几份来源合起来的：官方插件的误报清单和 SecPriv 的撤条规则给了第 2 条，Matt Pocock 的“linter 管的不报”给了第 3 条，`pre-pr-review` 对既有问题的处理（照报，但不计入这次改动）给了第 4 条，Google 的事实与偏好之分给了第 5 条，`pre-pr-review` 和 `omc-review` 的“写不出失败路径、复现不了”给了第 1、7 条。第 6 条对应 `oil-code-review` 的方案核对。

[视角清单](lenses.md) 里“脚本查不了、要自己扫的”七项，取自 `pre-pr-review` 的机械扫描清单，其中不能写成搜索的那几项；它的清单里能写成搜索的条目（被丢掉的返回值、启动了的定时器和监听器），并进了 `scripts/sweeps.py`。

`scripts/sweeps.py` 的 23 条规则来自几处：`pre-pr-review` 的做法是对新增行跑一遍搜索，每条命中当作一个问题打印出来，被丢掉的返回值、定时器和监听器两类直接取自它的清单；`code-review-skill` 速查清单里的危险信号给了调试残留、空的 catch、`unwrap`、待办、硬编码的凭据和显式的 `any`；`oil-code-review` 细则里的坏测试清单给了测试里写死的等待；`oil-delegate` 验收步骤里的“测试是否被删除、跳过或弱化”给了新跳过的测试。其余的（经过 shell 的命令、拼接的 SQL、关闭证书校验、解压外部来的压缩包这一类）是照同样的做法补的，属于通用的安全评审常识，不单独归到哪个来源。

## 看了没要的

| 没要的 | 为什么 |
| --- | --- |
| [`bmad-code-review`](https://github.com/bmad-code-org/BMAD-METHOD) | 只是一条命令的外壳：派几个评审者，汇总结果，评审方法本身在别处 |
| 官方插件的 `ci-review`，以及往 PR 上发评论、留行内评论的做法 | 本技能默认只读，结论写在对话里。往 GitHub 上发评论是对外的动作，用户要求时才做 |
| `pre-pr-review` 评审后直接修的 `--fix` | 评审和修改分开：用户要求修的时候才修，修完复审 |
| SecPriv 的 CWE、GDPR 条款映射和 0.8 的置信度门槛 | 那是安全和隐私专项审计用的，日常评审背不动 |
| `code-review-gate` 的合并门禁和落盘的审查快照 | 它靠脚本和落盘文件守住“审过的就是合并的”。本技能只在流程里写明“代码变了，结论作废”，不引入落盘文件 |
| Conventional Comments 的标签写法 | 报告用本技能的级别名，中文，不带表情符号 |
| 响应时限和团队度量指标（库里评审沟通指南的 24 小时、4 小时，Google 规范对评审速度的要求） | 那是给人组成的团队定的节奏。只取了“早审、常审”和“超过 400 行建议拆开” |
| 速查清单危险信号里的注释掉的代码、魔法数字、缺判空、硬编码的 URL | 前两样正则认不准，误报多；后两样必须结合上下文。都留给通读，不进机械扫描 |

## 许可证怎么查的

两个上游和 SecPriv 的许可证写在各自的 `SKILL.md` 或 `LICENSE` 文件里。其余仓库的许可证是 2026-12-09 用 GitHub 的仓库元数据接口查的；BMAD-METHOD 有许可证文件，但 GitHub 没能把它识别成某一种标准许可证。Conventional Comments 的仓库没找到，所以标了未查到。本技能没有复制这些来源的文字，列出许可证是为了说明来源和可追溯。
