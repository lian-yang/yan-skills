# GA4 报表核对

只读已有报表、请求和获准的数据源。核对属性、日期、筛选条件和事件、会话、用户等统计范围。金额和日期以报表的 `currencyCode`、`timeZone` 为准。仅有导出文件且缺少元数据时，把无法核对的部分标为未知。

## 先定可比较的粒度

新组合或字段报错时，依据属性元数据核对名称。核心报表可用 [checkCompatibility](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/checkCompatibility) 按同一字段与筛选条件检查。无法联查时拆表，先各自汇总到共同粒度。只有渠道成本时，不把整笔成本复制给每个事件。去重用户可能跨行出现，核总量用相同筛选下的独立总数。

## 逐项核对返回证据

- 对照 [rowCount](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/RunReportResponse) 和已取明细行数，按分页范围排查缺页或重复页。汇总行另计。空报表保留 `emptyReason`，不要直接当零。
- [响应元数据](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/ResponseMetaData)中，按请求日期范围顺序核对 `samplingMetadatas`。有采样时给出读取量与样本空间，不能把报表值再按比例放大。
- `subjectToThresholding` 为真表示受阈值约束，无法单凭它断定丢了数据或估计笔数。`dataLossFromOtherRow` 为真表示维度组合有合并，即使筛选后看不到 `(other)` 也要说明明细限制。

向经营实验交付可比区间、粒度、缺口和下一项核验。搜索点击、站内会话、关键事件、实收分别列。有共同归因键和匹配窗口才沿同一对象核对转化，否则止于趋势。
