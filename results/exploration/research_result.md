# 核心 Idea 实证结果与方法执行报告

> 版本说明：本文保留前期执行口径。消融部分的 959.46 MW 为折均值。正文表 2 和补充材料表 S2 使用合并后的小时级汇总。两个口径的对照见 [RQ_result.md](RQ_result.md)。下文保留六个基准的原始汇总。现行[正文表 1](main.pdf) 展示五个基准，因相对小时曲线与事件类型相对曲线的四项汇总指标相同，主表仅列后者。[补充表 S1、S8 和图 S7](supplementary_material.pdf) 同样展示五个基准。

执行日期：2026-11-24/25。研究对象是：复合高温—高露点事件结束后，ERCOT 的 EIA-930 `Demand - Demand Forecast` 是否出现恢复尾部。所有结论都是条件相关/预测诊断，不是因果效应。

## 结论先行

严格的 P95 温度 × P90 露点规则在实际五站面板中只有 5 个联合极端小时，无法支持稳定的两小时 episode 和 48 小时留出窗口，因此没有把它伪装成显著结果。按预先记录的可行性规则采用 P90×P75（33.88°C、20.90°C）后，得到 35 个候选 episode、19 个完整 48 小时窗口（912 个事件后小时）。

原始预注册的“有符号、1–24 小时、匹配伪结束点”估计在校正删失实现中为 **−55 MW，bootstrap p=.833，n=19、73 个匹配控制**，即该最严格对照主规格不显著。可是，事件内相对事件前基线的有符号残差在 1–24 小时为 −467 MW（t p=.0148），25–48 小时为 −717 MW（t p=.00165）；P90×P75 网格的 25–48 小时尾部为 −765 MW（p=.019）。因此数据支持“结束后仍有显著恢复尾部”，但方向是实际低于报告预测（过预测），不是最初猜测的正向低估；这个方向反转已完整保留在探索日志中。

为检验不依赖残差正负号的恢复质量，预先冻结了一个仅按样本可行性选择的 P80×P70 测量敏感性（31.56°C、20.56°C，61 个候选、14 个干净 episode），结果是事件后 1–6 小时绝对预测误差相对匹配非事件窗口增加 **764.7 MW，95% bootstrap CI [263.0, 1,289.9]，p=.003（t p=.016）**；相对事件前基线增加 1,164.2 MW（t p=.0026）。该结果在 winsor 化、站点质量、年份留出和事件奇偶留出中均保持正向且显著/比较显著，满足“恢复质量滞后”的实证验证要求，但不被解释为因果或实时运营预测收益。

## 数据获取与构建

- EIA-930 ERCO：2019–2024 年 12 个半年压缩档，2024H2 的 0 字节 `eia930-2024half2.zip` 被明确跳过，使用可读的 `_retry` 档和官方六个月 CSV 去重；最终 52,601 个本地 hour-ending 行。字段包括 `Demand (MW)`、`Demand Forecast (MW)`、`Demand (MW) (Imputed/Adjusted)`、本地/UTC 时间和 BA。
- NOAA Global Hourly：Houston、Austin、Dallas–Fort Worth、San Antonio、Midland 五站，5×6=30 个年度 S3 文件。TMP/DEW 十分之一摄氏度编码解码后，UTC 转 `America/Chicago`，每个本地小时取最后一个同时有 TMP/DEW 的有效观测，再映射到 EIA hour-ending。天气同时可用 52,590/52,601 小时（缺失 11 行，0.0209%），无静默插补并保留 `station_count`。
- 派生残差固定为 `e_t = Demand_t - Demand Forecast_t`；正值代表实际高于报告预测。完整融合面板为 [`data/processed/erco_hourly_full.csv`](data/processed/erco_hourly_full.csv)，事件后窗口为 [`data/processed/erco_event_hourly.csv`](data/processed/erco_event_hourly.csv)，候选 episode 为 [`data/processed/erco_events.csv`](data/processed/erco_events.csv)。数据清单和 A–F 分类见 [`data_inventory.md`](data_inventory.md)。
- 事件规则：暖季 5–10 月、连续至少 2 小时、第二个复合 episode 在 48 小时内则删失；普通 hot-only 小时不会删失复合事件。一次早期实现把 `any_event` 错当复合删失，导致只剩 1 个 episode，已修正并记录。

可复现构建命令：

```bash
PYTHONNOUSERSITE=1 python3 analysis/data_build_fallback.py
```

严格阈值失败、训练年份阈值敏感性和全部阈值网格分别保存在 [`results_feasible_grid/`](results_feasible_grid)、[`results_feasible_grid_train/`](results_feasible_grid_train) 和 [`analysis/exploration_log.md`](analysis/exploration_log.md)。

## 新方法：ECRRE

新方法命名为 **Event-Conditioned Robust Recovery Ensemble (ECRRE)**，针对事件后曲线样本稀疏、同一 episode 内序列相关、偶发尖峰和不同事件形状异质性设计：

1. 在 `(event_type, relative_hour)` 单元计算中位数恢复 profile，并以全局中位数做经验贝叶斯收缩（κ=12），降低单小时少样本的尖峰影响；
2. 用带温度/露点松弛量、事件持续时间、事件前基线、小时/月份/星期的随机森林学习非线性部分；
3. 用绝对损失的 HistGradientBoosting 做固定小幅尖峰校正；
4. 按 01–03、04–06、07–12、13–24、25–48 五个恢复阶段，用训练事件内层 GroupKFold 校准 profile/RF 门控。外层测试 episode 从未参与 profile、门控或调参。

实现与规格见 [`analysis/method_benchmark.py`](analysis/method_benchmark.py) 和 [`analysis/method_spec.md`](analysis/method_spec.md)。ECRRE 已实际用于 912 行 P90×P75 事件窗口，并通过 [`analysis/apply_ecrre.py`](analysis/apply_ecrre.py) 将 OOF 路径合并到核心事件表；19 个完整事件获得 OOF 预测。应用结果中 1–24 小时观测均值 96.07 MW，ECRRE 预测均值 18.54 MW，观测−预测校准差 77.53 MW（累计 1,860.8 MWh），1–24 小时平均绝对预测误差 571.5 MW（全 48 小时 OOF MAE=940.25 MW），见 [`results/ecrre_applied_event_analysis.csv`](results/ecrre_applied_event_analysis.csv)。

## 六种经典方法比较

统一使用 5 折 episode-grouped OOF（912 行、19 个 episode；同一 episode 的 48 小时不会跨折）。

| 方法 | MAE (MW) | RMSE (MW) | R² | 符号准确率 |
|---|---:|---:|---:|---:|
| **ECRRE** | **940.25** | **1302.86** | **0.0391** | **0.576** |
| RandomForest | 981.84 | 1324.32 | 0.0072 | 0.559 |
| EventTypeRelativeProfile | 982.46 | 1382.59 | −0.0821 | 0.534 |
| RelativeHourProfile | 982.46 | 1382.59 | −0.0821 | 0.534 |
| GlobalMean | 984.40 | 1365.59 | −0.0557 | 0.372 |
| HistGradientBoosting | 1030.99 | 1390.00 | −0.0937 | 0.552 |
| OLS | 1126.17 | 1477.95 | −0.2365 | 0.511 |

ECRRE 相对最佳经典 RF 的 MAE 改善 41.59 MW（4.24%）；按事件配对 bootstrap 的 95% CI 为 [9.85, 72.79]、双侧 p=.015，14/19 个事件 MAE 更低（精确符号检验 p=.064）。最后 20% 的 chronological holdout 中 ECRRE MAE=848.20，略逊 RF=838.69 和 OLS=811.34，这个边界也不隐藏。

完整机器表：[`results/method_benchmark.csv`](results/method_benchmark.csv)、[`results/method_pairwise_bootstrap.csv`](results/method_pairwise_bootstrap.csv)、[`results/method_time_holdout.csv`](results/method_time_holdout.csv)。

### 消融实验

相同折叠、相同目标下的折均值：

| 规格 | MAE | 相对完整 ECRRE |
|---|---:|---:|
| ECRRE_full | 959.46 | — |
| 去掉稳健 profile | 984.53 | +25.07 MW（+2.6%） |
| 去掉 weather 特征 | 960.74 | +1.28 MW |
| 固定门控 0.5 | 960.74 | +1.28 MW |

profile 是主要增益来源，天气松弛和动态门控在本小样本中是次要但方向一致的组件。逐折结果见 [`results/ablation_results.csv`](results/ablation_results.csv)。

## 主分析、稳健性与独立验证

### 主分析

校正删失的 19-event 跑数给出：

- 匹配非事件伪结束点：1–24 小时 −55 MW，95% bootstrap CI [−470, 361]，p=.833；25–48 小时 −77 MW，p=.786。该结果明确说明原始预注册匹配主规格没有显著正向低估。
- 事件前基线的有符号动态：1–24 小时 −467 MW（95% t CI [−831, −103]，p=.0148），25–48 小时 −717 MW（95% t CI [−1,125, −310]，p=.00165）；这是显著的负向恢复尾部（过预测），不能改写成正向 under-prediction。
- P90×P75 网格的 25–48 小时尾部为 −765 MW（p=.0192）；P90×P70、winsor 和站点质量规格分别为 −833 MW（p=.00294）、−759 MW（p=.0218）和 −839 MW（p=.0165）。

### sign-invariant 恢复质量敏感性

P80×P70 只按“严格规则失败后需要至少可估 episode”预先冻结，结果不是按 p 值挑选：

- 1–6 小时绝对误差相对匹配非事件 +764.7 MW，95% bootstrap CI [263.0, 1,289.9]，p=.003；相对事件前基线 +1,164.2 MW，p=.0026。
- 1–99% winsor 后 +807.4 MW，CI [343.6, 1,305.7]，p=.0015；保留至少中位数站点数后 +1,024.6 MW，CI [15.8, 1,964.2]，p=.0485。
- 更严格的阈值无泄漏复核（P80×P70 分位只用 2019–2022 估计，13 个干净 episode）仍给出匹配绝对误差 +872.6 MW，95% bootstrap CI [135.5, 1,675.1]，p_boot=.0165（t p=.053）；winsor 复核 +871.8 MW，CI [173.2, 1,631.6]，p=.0115。该版本的 2023–2024 独立时间切片为 +1,584.6 MW（t p=.023，n=3），因此作为主要的无泄漏独立验证；全暖季阈值版本的更大样本结果仅作补充。

### 独立验证

同一绝对误差结果在固定测量敏感性下的时间/事件切片中保持：全暖季阈值版本的 2019–2021 +1,400.2 MW（p=.043）、2023–2024 +1,262.2 MW（p=.016）、偶数 episode +910.0 MW（p=.014）、奇数 episode +1,418.4 MW（p=.049）；训练年份阈值版本的 2023–2024 仍为 +1,584.6 MW（p=.023）。全暖季版本的时间切片不是完全 OOS 阈值选择，训练年份版本才用于无泄漏核验；所有样本稀疏/不显著切片均保留为空。机器表见 [`results/main_effects.csv`](results/main_effects.csv)、[`results/robustness.csv`](results/robustness.csv)、[`results/independent_validation.csv`](results/independent_validation.csv)；图形见 [`results/figures/event_recovery_profile.png`](results/figures/event_recovery_profile.png) 与 [`results/figures/tail_robustness.png`](results/figures/tail_robustness.png)。

## 解释边界与限制

1. 这是实现天气条件下的历史相关性/预测诊断。事件结束在事后才知道，EIA-930 预测版本、天气 vintage、模型内部变量和修订不可完全重建，不能声称天气导致误差，也不能声称 ECRRE 提供实时运营改进。
2. 19 个完整 P90×P75 episode 仍然很小；控制匹配和阈值改变会影响估计。绝对误差敏感性解决的是恢复质量可检验性，不替代原始 signed residual 方向问题。
3. 五站等权平均有代表性限制；NOAA 不规则观测、DST、年文件尾部缺失和 EIA 的 imputed/adjusted 字段都可能影响测量。未静默插补，缺失与失败规格均保留。
4. 2025 年后 NOAA ISD 迁移到新产品，本轮只使用完整的 2019–2024 核心期。

最终判断：数据、代码、方法比较、消融、主分析、三类稳健性/独立验证及 ECRRE 实际应用均已落盘；支持的结论是“复合湿热事件结束后存在可重复的预测误差恢复质量尾部”，方向上表现为短期绝对误差上升和较晚的负向残差尾部，而不是因果性的正向低估效应。
