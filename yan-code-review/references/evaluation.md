# 回归与评测

在 `~/skills/yan-code-review` 执行。测试依赖本机 Git、Python 3.10+ 与已登记的上游。Git 场景使用临时仓库和虚构凭证，结束自动清理。先确认依赖，再运行测试。

```bash
python3 -B ../yan-skills/scripts/yan.py check yan-code-review
python3 -B -m unittest discover -s tests
python3 -B scripts/score_review.py tests/benchmark/trial.json
```

最后一条只重算标注。测试覆盖统一范围、工作区与暂存区、分支分叉、同名删除和重建、敏感输出、文件分组、位置漂移、覆盖缺口、跨轮复验、评分误差。断言不通过时定位输入、脚本或题目差异，不改预期迁就实现。

## 评审题集

1. 独立评审者只看 [题面](../tests/benchmark/cases.md) 和待测技能的评审原则。题面是缩减的改动，范围已给，不去审技能仓库。逐题记录结论、行号、触发后果和重要行为变化。不要让评审者读取答案、已标注试跑或评分脚本。
2. 评审完成后，评分人按 [答案](../tests/benchmark/expected.json) 对照触发路径和后果。语义相符才赋对应 `root`，误报单独命名，保留原严重度与主行号。无缺陷给空数组，没审的题不写。行为变化单独标注。格式见 [标注示例](../tests/benchmark/trial.json)。
3. 用新标注路径替换上面的 `trial.json`。每题可填实测 `seconds/input_tokens/output_tokens`，缺测保留 null，不猜用量。比较版本时固定模型、权限、题面与评分口径，保留每轮独立结果。若有逐会话记录可另按 yan-skills 的 health 格式汇总。
4. `must_fix_recall` 分母为答案里的阻塞根因数，漏题也算漏检。`false_discovery_rate` 为报告项中未正确匹配的比例，含重复报告或错误定级。`correct_location_rate` 只核对命中项的主行号。`omitted_rate` 衡量漏题，实际仓库的漏审另看 `coverage.pending`。`clean` 统计无缺陷题未误报的数量，`impact` 统计正确标出的独立行为变化。

2026-12-26 的 `trial.json` 来自一次独立只读试答，评分人按根因归一化。R1–R3 是 v0.3.1 已复现问题的缩减版，B1–B4 是合成场景。该轮只验证题面和评分流程，没有测量真实 PR 上的召回、耗时或模型费用。扩题时优先加入有真实复现证据、已脱敏且与现有题不同的失败模式。
