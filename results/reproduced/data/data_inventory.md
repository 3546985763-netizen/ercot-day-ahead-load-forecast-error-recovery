# 数据清单

- 下载/构建日期：2026-12-01
- EIA-930 ERCO：`data/raw/eia930-*.zip`（2019–2024 半年档，2024H2 使用 `_retry` 有效档）与官方 `EIA930_BALANCE_2024_Jul_Dec.csv`；字段 Demand、Demand Forecast、Local/UTC hour-ending；A–F=F；2019–2024。已知 0 字节 `eia930-2024half2.zip` 不进入处理；重复官方/Zenodo 档按本地 hour-ending 去重。
- NOAA Global Hourly：优先使用 30 个 `data/raw/noaa_<station>_<year>_s3.csv` 年度 S3 文件（5 站×2019–2024，来源 NOAA Global Hourly PDS）；TMP/DEW、DATE、站点；A–F=F；温度/露点按十分之一摄氏度解码，转换 UTC→America/Chicago 后取每小时最后一条有效观测。旧的 `noaa_*_2019_2024.csv` API 聚合文件因服务端行数上限仅作审计备份，不参与本次融合。
- 融合键：`timestamp_local`；五站等权平均，保留 `station_count`，不静默插补。
- 处理产物：`data/processed/erco_hourly_full.csv`（全时段）、`erco_event_hourly.csv`（事件后 1–48 小时）、`erco_events.csv`。
- 行数：EIA=52601, 融合=52601, 事件后窗口=912, episode=35；温湿度缺失率见处理表。
- 事件阈值：严格 P95×P90 交集小时数=5；若为空，主测量采用可行联合尾部 P90×P75，并在结果中保留严格规则失败记录。
- 限制：NOAA 观测不规则、站点代表性和 DST 需审计；EIA 修订/插补/pseudo-tie 需质量筛选；本构建未对缺失天气做插值。
