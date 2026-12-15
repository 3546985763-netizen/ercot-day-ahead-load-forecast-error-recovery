# 机制数据获取与失败审计（2026-11-25）

本轮首先复用已经审计的 EIA-930/NOAA 数据，避免把事后模型输出当作新观测。为检验缓解机制，额外检查了 ERCOT 的公开需求响应入口：

- ERCOT [Public Data Access Portal](https://www.ercot.com/services/mdt/data-portal)：可访问部分过期报告，但没有与 2019–2024 EIA-930 ERCO 小时预测残差逐事件对齐的住宅/工业 DR 部署时间戳和处理组标识。
- ERCOT [Load Resource Participation](https://www.ercot.com/services/programs/load/laar/index.html) 与 ERS 文档：提供项目定义、月度/资源层面的参与信息；历史报告的可用日期、粒度和权限不足以把 19 个完整湿热 episode 标记为干预或对照。
- ERCOT [Demand Response Market Notice](https://www.ercot.com/services/comm/mkt_notices/M-A071426-01)：说明 REP 需提交事件日期、起止时间和 ESI ID，但该材料不是 2019–2024 的公开逐事件历史档，也无法连接本轮 BA 总量预测残差。
- LLNL [ISO-DART ERCOT demand-response documentation](https://software.llnl.gov/ISO-DART/isos/ercot/demand-response.html)：确认 NP3-108 月度 Load Resources 报告可下载、NP3-107 ERS 历史有限；其月度区域汇总没有事件级 ESI/干预强度，不能用于当前机制识别。

因此 B3（真实需求响应/热储能）保留为“暂不可检验”，不是“未获支持”或“稳健反证”。当前缓解机制分析使用严格 episode-grouped OOF 的 ECRRE 作为算法校准干预，并将其与自然快速冷却候选分开报告。

F3（空间代表性错配）也保留为暂不可检验：五站 `station_count` 在 19 个完整事件窗口中恒为 5；缺少 ERCOT weather-zone 权重和历史 forecast-vintage，不能把站点离散度直接解释为预测模型的空间错配。审计文件见 `results/deepening/spatial_mismatch_audit.json`。
