# 数据清单

- 下载/构建日期：2026-11-24
- EIA-930 ERCO：`data/raw/eia930-*.zip`（2019–2024 半年档，2024H2 使用 `_retry` 有效档）与官方 `EIA930_BALANCE_2024_Jul_Dec.csv`；字段 Demand、Demand Forecast、Local/UTC hour-ending；A–F=F；2019–2024。已知 0 字节 `eia930-2024half2.zip` 不进入处理；重复官方/Zenodo 档按本地 hour-ending 去重。
- NOAA Global Hourly：优先使用 30 个 `data/raw/noaa_<station>_<year>_s3.csv` 年度 S3 文件（5 站×2019–2024，来源 NOAA Global Hourly PDS）；TMP/DEW、DATE、站点；A–F=F；温度/露点按十分之一摄氏度解码，转换 UTC→America/Chicago 后取每小时最后一条有效观测。旧的 `noaa_*_2019_2024.csv` API 聚合文件因服务端行数上限仅作审计备份，不参与本次融合。
- 融合键：`timestamp_local`；五站等权平均，保留 `station_count`，不静默插补。
- 处理产物：`data/processed/erco_hourly_full.csv`（全时段）、`erco_event_hourly.csv`（事件后 1–48 小时）、`erco_events.csv`。
- 行数：EIA=52601, 融合=52601, 事件后窗口=912, episode=35；温湿度缺失率见处理表。
- 事件阈值：严格 P95×P90 交集小时数=5；若为空，主测量采用可行联合尾部 P90×P75，并在结果中保留严格规则失败记录。
- 限制：NOAA 观测不规则、站点代表性和 DST 需审计；EIA 修订/插补/pseudo-tie 需质量筛选；本构建未对缺失天气做插值。

## 可复现来源与字段审计

- 官方入口（访问日 2026-11-24）：EIA-930 说明 <https://www.eia.gov/electricity/930-content/about.html>；六个月 CSV 示例 <https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2024_Jul_Dec.csv>；NOAA Global Hourly 年度对象 <https://noaa-global-hourly-pds.s3.amazonaws.com/2024/72253012921.csv>；ISD 说明 <https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database>。
- EIA 原始文件：12 个 2019H1–2024H2 半年压缩档，另保留官方 2024H2 CSV。已发现的 `data/raw/eia930-2024half2.zip` 为 0 bytes/不可读，明确跳过；实际使用同周期的 `eia930-2024half2_retry.zip` 和官方 CSV，并按 ERCO 本地 hour-ending 去重。字段逐项为 `Balancing Authority`、`Data Date`、`Hour Number`、`Local Time at End of Hour`、`UTC Time at End of Hour`、`Demand Forecast (MW)`、`Demand (MW)`、`Demand (MW) (Imputed)`、`Demand (MW) (Adjusted)`。
- NOAA 原始文件：5 个站点（Houston 72243012960、Austin 72254013904、Dallas–Fort Worth 03927、San Antonio 12921、Midland 23023）× 6 个年度 S3 CSV，共 30 个完整年度文件。使用字段 `STATION`、`DATE`、`TMP`、`DEW`、`LATITUDE`、`LONGITUDE`；TMP/DEW 的 ISD 十分之一摄氏度编码除以 10，9999/99999 哨兵值置为缺失，保留质量/缺测而不插补。San Antonio 2020 与 Midland 2023 存在年度自然缺测，`station_count` 保留并用于质量敏感性。
- 时间连接：NOAA `DATE` 先按 UTC 转 `America/Chicago`，在每个本地小时取最后一个同时有 TMP/DEW 的观测，再把观测小时转为 EIA hour-ending（本地 floor + 1 小时）；EIA 本地/UTC 两列同时保留用于 DST 审计。融合后 52,601 行，其中 TMP/DEW/`station_count` 同时可用 52,590 小时（11 行缺失）；起止覆盖 2019-01-01 至 2024-12-31，残差定义严格为 `Demand - Demand Forecast`（正值=实际高于报告预测）。
- A–F 分类：A（新闻/文本）=不适用；B（多源时间/空间连接）=EIA×NOAA 本地小时融合；C（趋势/搜索代理）=不适用；D（规则测量）=TMP×DEW 联合分位与连续 episode；E（衍生量）=Demand−Forecast、事件后均值/累计量/绝对误差变化；F（原始观测）=EIA Demand/Forecast 与 NOAA TMP/DEW。每一类的原始字段、处理脚本和输出路径均可追溯。
- 事件审计：严格 P95×P90（阈值 35.44°C/21.98°C）只有 5 个合格小时，连续且可留出 48 小时的 episode 不足，因此没有把空/稀疏规格伪装成主结果；主测量使用可估计的 P90×P75（33.88°C/20.90°C）联合尾部，候选 episode=35，完整 1–48 小时窗口=19（912 行）。`results_feasible_grid/threshold_grid.csv` 和 `results_feasible_grid_train/threshold_grid.csv` 保留所有阈值网格及失败规格。
- 代码/产物：原始解析与事件构建 `analysis/data_build_fallback.py`；严格审计构建 `analysis/data_build.py`；校正后的事件网格与稳健性 `analysis/feasible_grid_analysis.py`；方法基准 `analysis/method_benchmark.py`；ECRRE 应用 `analysis/apply_ecrre.py`；最终汇总 `analysis/finalize_results.py`。主要处理表为 `data/processed/erco_hourly_full.csv`、`erco_event_hourly.csv`、`erco_events.csv`，方法和统计表位于 `results/`。
- 覆盖审计：EIA 本地 hour-ending 去重后 52,601 行；春季 DST 跳过小时和秋季重复小时按 UTC 审计保留一条，2019 年首个小时边界单独记录。五站天气同时可用小时 52,590，缺失 11/52,601（0.0209%，主要为 DST/年度文件尾部），未做插补；`station_count` 和缺失行保留在面板中。
- 阈值版本边界：`data_build_fallback.py` 的可行产品按全 2019–2024 暖季分位构建；`results_feasible_grid_train/` 与 `analysis/core_event_analysis.py` 另做 2019–2022 训练阈值审计。P80×P70 绝对误差敏感性同样是全暖季固定测量敏感性，时间切片用于独立结果核验而非完全 OOS 阈值选择。
- 版本对照：早期严格脚本 `analysis/data_build.py` 在截断的 NOAA API 聚合文件上曾得到 8 个候选 episode（其中 3 个删失）；该结果只作失败审计，最终 S3 年度文件产品以 5 个严格联合小时、35 个可行候选及 19 个完整窗口为准。

## 深入研究新增机制变量（2026-11-25）

- 本轮没有新增外部原始数据；机制分析复用已审计的 `data/processed/erco_event_hourly_feasible.csv` 与 ECRRE 的 episode-grouped OOF 预测 `results/method_predictions_oof.csv`。因此新增变量属于 B（多源融合后机制轨迹）和 E（可追溯衍生量），不把模型输出冒充新的观测。
- 缓解干预变量：`ecrre_pred` 为严格 episode-grouped OOF 的预测残差；把报告预测调整为 `forecast + ecrre_pred` 后，校正残差为 `residual - ecrre_pred`。`gain_abs=|residual|-|corrected residual|`、`gain_sq=residual²-(corrected residual)²`，单位分别为 MW、MW²。结果见 `results/deepening/mitigation_ecrre.csv`、`mitigation_ecrre_leave_one_out.csv` 和 `mitigation_ecrre_chronological.csv`。
- 冷却机制变量：对每个完整 episode，以事件后第 1 小时的 NOAA 五站均值温度/露点为基准（事件固定效应吸收该基准差异），构造 `cool_temp=-(temp_t-temp_h1)`、`cool_combined=-[(temp_t-temp_h1)+(dew_t-dew_h1)]`；正值表示相对第 1 小时进一步下降。结果变量为 `abs_residual` 与 `sq_residual`，并按事件和相对小时固定效应聚类推断。事件级小时 3/6 的相位差检验另存 `results/deepening/cooling_event_phase_contrast.csv`，主/稳健结果见 `cooling_refutation.csv`。
- 覆盖与局限：机制样本为 19 个无删失 episode、912 个后事件小时；ECRRE 是回顾性校准干预，不能解释为实时因果改善。冷却变量是实现天气的事后路径，固定效应检验只能支持限定情境的理论预测反证，不能推广为所有降温过程均有害。
- 形成机制变量：`results/deepening/formation_mechanism_event.csv` 由完整事件窗口重构 `baseline_residual`（事件开始前 24 小时非事件残差均值）、`duration_h`、温度/露点超阈值 degree-hour、联合热湿负荷、事件后 1–6/1–12/1–24/25–48 小时的 signed residual、绝对误差和 `overprediction=-residual`。阈值和窗口与主分析相同，变量只使用事件结束前天气或后事件结果的预先固定窗口，不插补。
- 形成机制代码/结果：`analysis/deepening/formation_mechanism.py`（入口 `formation_analysis.py`）及 `results/deepening/formation_persistence_main.csv`、`formation_persistence_robustness.csv`、`thermal_memory_refutation_main.csv`、`thermal_memory_refutation_robustness.csv`。19 个事件、48 小时内按 episode 聚类；多暴露×窗口的方向检验采用 Holm 家族校正。
- 形成机制补充审计：`formation_phase_profile.py` 计算固定相位的绝对误差脉冲，`formation_time_validation.py` 按 2019–2021/2023–2024 做 F4 时间切片；输出分别为 `formation_phase_profile.csv` 和 `formation_persistence_time_validation.csv`。两者均是事件级/聚类的描述性稳健检查，不新增观测或因果识别。
- 空间候选审计：事件窗口的五站 `station_count` 恒为 5，且没有 ERCOT weather-zone forecast 权重或 vintage，不能把站点离散度识别为空间错配机制；状态和所需外部字段见 `results/deepening/spatial_mismatch_audit.json`，不作为未获支持或反证。
- 方法阶段性审计：`results/deepening/ecrre_phase_comparison.csv` 以 episode 为重采样单位，按 1–6、7–12、13–24、25–48 小时比较 ECRRE 与六种基准的 MAE；该表用于识别 ECRRE 的作用阶段，不改变原始全窗 OOF 基准结果。
- 形成机制新增衍生量：`analysis/deepening/formation_analysis.py` 从事件前残差均值构造 `baseline_residual`，从事件持续区间的 NOAA 温度/露点构造 `duration_h`、累计温度超额、`moisture_load_degree_h`（累计露点超额）和 `joint_heat_moisture_load`；从后事件窗口构造 1–6、1–12、1–24、25–48 小时 `post_residual`、`overprediction=-residual` 与绝对误差。单位分别为小时、°C·h、°C·h 和 °C²·h；未新增外部原始数据，分析单位为 19 个完整 episode，结果路径为 `results/deepening/formation_mechanism_event.csv` 及其主/稳健性表。局限是事件数小、暴露度与持续时间相关，故使用 episode 置换、block bootstrap、winsor 和逐事件剔除，并将 25–48 小时不稳定结果保留为未决而非反证。
