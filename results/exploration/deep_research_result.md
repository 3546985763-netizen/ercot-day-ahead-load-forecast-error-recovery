# 深入研究结果：RQ1 的形成与缓解机制

> 版本说明：本文保留前期机制分析记录。供引用的现行证据措辞与结果口径见 [主文稿](main.pdf) 和 [补充材料](supplementary_material.pdf)。

> 前期结果备查。全文定稿的展示表沿用正文表 1 的五个基准。另一个已测试基准 Relative-hour Profile 的全窗口 MAE 及其他指标见 [前期执行报告](research_result.md)。其全窗口配对 MAE 差异为 42.21 MW，95% CI [12.98, 73.88]，bootstrap p < 0.001，19 个事件中 ECRRE 在 14 个事件的 MAE 更低，符号检验 p = 0.0636。时间留出指标依次为 MAE 901.98 MW、RMSE 1163.39 MW、R² −0.0638 和残差符号预测准确率 0.5313。其分阶段配对差异分别为早期 +156.68 MW（95% CI [9.66, 304.20]，bootstrap p = 0.0370）、中期 +17.73 MW（95% CI [−56.98, 102.96]，bootstrap p = 0.6603）、后期 +43.89 MW（95% CI [−11.97, 100.29]，bootstrap p = 0.1232）。

执行日期：2026-11-25。本文完整执行了根目录 [`深入研究.md`](深入研究.md) 的机制识别、文献检索、主分析、稳健性/反证和理论贡献判断要求。所有机制结论都明确区分相关性、预测诊断与因果机制。

## 一、已有发现与本轮机制类型判断

前序 RQ1 是：**复合高温—高露点 episode 结束后，ERCOT EIA-930 的 `Demand - Demand Forecast` 是否存在 24–48 小时恢复滞后？**

前序数据和主结果已经确认：

- 严格预注册 P95 温度 × P90 露点在五站面板中只有 5 个联合小时，不能支持稳定 episode；透明采用可行 P90×P75 规则，得到 35 个候选 episode、19 个无删失 48 小时窗口（912 个后事件小时）。
- 匹配伪结束点的有符号 1–24 小时估计为 −55 MW（bootstrap p=.833），因此不能声称原始“正向低估”预测成立。
- 事件内相对事件前基线的残差在 1–24 小时为 −467 MW（p=.0148），25–48 小时为 −717 MW（p=.00165）；P80×P70 绝对误差敏感性在 1–6 小时相对匹配窗口增加 764.7 MW（95% bootstrap CI [263.0, 1,289.9]，p=.003）。更稳妥的前序现象是：事件结束后出现短期绝对误差脉冲，并伴随较晚的负向残差尾部。

这一现象同时需要解释“为什么形成”和“什么能够缓解”，故本轮选择两种机制识别类型，并按“形成 → 缓解”顺序开展。形成机制的主问题是误差尾部来自事件暴露本身，还是来自预测误差状态/转折过程的持续；缓解机制的主问题是事件条件化校准或自然天气变化能否缩短该尾部。两类均限于历史相关性和回顾性预测诊断。

## 二、文献寻找与候选理论

### 检索范围

2026-11-25 以 “building thermal inertia / temperature-humidity lag / heatwave load recovery / forecast weather error / load forecast residual / demand response rebound / thermal storage” 及 ERCOT/EIA-930 组合词检索 Crossref、期刊页面、开放 PDF、ERCOT 官方材料和 ISO-DART 文档；追溯相似论文的理论命题与可观察预测。分区采用 SCImago/SJR 2023（Niu et al. 的期刊分区按 2025 页面核对；不同分区体系不混用）。本轮核验的 *Nature Communications*、*IEEE TSG*、*IEEE TPWRS*、*International Journal of Forecasting*、*Energy*、*Environmental Research Letters*、*Applied Energy* 和 *Journal of Energy Storage* 均为该体系对应年份的 Q1；分区不是机制证据，只用于文献质量记录。不能直接迁移的论文只作为理论依据，不当作当前结果。

| 候选路径 | 可核查文献与理论命题 | 向本研究的可观察预测 |
|---|---|---|
| 热惯性/路径依赖 | Wang & Bielicki (2018), *Energy* 142:473–485；Niu et al. (2025), *IEEE Transactions on Smart Grid* 17(3):2490–2505。两者讨论建筑热容、行为滞后或温湿度变化后的负荷 forward lag。 | 事件持续/累计热湿暴露越大，终止后的负向 over-prediction 或绝对误差应越大/恢复越慢。 |
| 湿度热应激 | Maia-Silva et al. (2020), *Nature Communications* 11:1686；Rastogi et al. (2021), *Environmental Research Letters* 16:114017。高温下湿度/表观温度会放大冷却需求。 | 累计露点超额或联合热湿暴露应增加后事件误差，尤其是负向尾部。 |
| forecast-state / 天气预测错配 | Taylor & Buizza (2003), *International Journal of Forecasting* 19:57–70；Fay & Ringwood (2010), *IEEE Transactions on Power Systems* 25(3):1751–1758。实际天气和预测天气的差异会造成短期负荷预测误差，组合/校准可缓解。 | 事件前残差均值应预测事件后残差水平；事件条件化 OOF 校准应降低后事件误差。 |
| 需求响应/热储能缓解 | Wang et al. (2023), *Nature Communications* 14:6202；Meng et al. (2023), *Journal of Energy Storage* 73:108872；Tang & Wang (2019), *Applied Energy* 242:873–882。随机需求响应和热储能可削峰、抑制 rebound。 | 若有干预数据，DR/储能应减弱后事件脉冲；本轮 EIA-930 无事件级干预字段，故只保留为暂不可检验候选。 |

候选编号和原始事前判定保存在 [`analysis/deepening/research_plan.md`](analysis/deepening/research_plan.md)。第一轮后追加 F4“日前预测误差状态持续性”，因为前序结果提示 signed tail 与绝对误差脉冲可能由不同过程形成；追加规则和多重比较范围均保留在计划中。

## 三、数据、变量与识别边界

- 数据沿用已审计的 EIA-930 ERCO 2019–2024 半年档和 NOAA Global Hourly 五站年度 S3 文件；完整面板 52,601 行，天气同时可用 52,590 行，未静默插补。来源、下载日期、字段、键和 A–F 分类见 [`data_inventory.md`](data_inventory.md)。
- 机制样本为 19 个完整 episode、912 个后事件小时；同一 episode 的小时全部按 episode 聚类或以 episode 为 bootstrap 单位，避免把 48 小时误当成 48 个独立事件。
- 形成变量：事件前 24 小时非事件残差均值 `baseline_residual`；事件持续时间 `duration_h`；温度超额、露点超额和联合热湿 degree-hour；事件后 1–6、1–12、1–24、25–48 小时 `post_residual`、`overprediction=-post_residual` 和绝对误差。
- 缓解变量：严格 episode-grouped OOF 的 ECRRE 预测残差；`gain_abs=|residual|-|residual-ecrre_pred|`，`gain_sq=residual²-(residual-ecrre_pred)²`；以及相对于事件后第一小时的温度下降 `cool_temp` 和温度+露点下降 `cool_combined`。这些是可追溯衍生量，不是新增观测。
- 主要识别限制：EIA-930 的预测 vintage、ERCOT weather-zone 权重、模型内部状态和真实 DR/储能调度不公开；NOAA 是实现天气而非预测天气。因此所有结果均为机制一致性/反证证据，不是因果中介估计。
- A–F 分类延续数据清单：EIA/NOAA 原始观测为 F，多源本地小时融合为 B，联合阈值/episode 测量为 D，机制暴露、baseline、cooling 和误差收益为 E；本轮没有为了套用 A 或 C 制造文本/代理变量。

## 四、现象形成机制识别

### F4：日前预测误差状态持续性——稳健支持

**机制路径与假设。** 若运营日前预测的 bias/状态没有在每个小时完全重置，事件结束后的残差应部分继承事件前 24 小时残差水平，而且继承系数应随相对小时衰减。这是 forecast-error persistence 的形成路径，不把它等同于天气导致的热惯性。

**主分析。** 对每个后事件小时估计

`residual_it = α + β baseline_residual_i + relative-hour FE + ε_it`，

其中 `baseline_residual_i` 完全由事件开始前窗口构造；标准误按 episode 聚类。结果如下：

| 后事件窗口 | β（MW/MW） | episode-cluster SE | 95% CI | p | 事件级 Spearman ρ |
|---|---:|---:|---:|---:|---:|
| 1–6 h | 1.610 | 0.567 | [0.498, 2.721] | .0045 | .591 |
| 1–12 h | 1.150 | 0.411 | [0.345, 1.955] | .0051 | .674 |
| 1–24 h | 0.745 | 0.331 | [0.096, 1.394] | .0244 | .539 |
| 25–48 h | 0.295 | 0.095 | [0.109, 0.481] | .0019 | .467 |

四个窗口的系数和事件级相关均为正，且系数从 1–6 小时的 1.61 降至 25–48 小时的 0.30，符合“误差状态记忆逐步衰减”的过程预测。逐小时主表见 [`results/deepening/formation_persistence_main.csv`](results/deepening/formation_persistence_main.csv)。

**稳健性分析。**

1. **Episode block bootstrap（2,000 次）**：斜率 CI 分别为 [0.578, 2.621]、[0.428, 1.863]、[0.161, 1.357]、[0.076, 0.561]；bootstrap 斜率≤0 的比例为 0、0、.001、.011。
2. **1%/99% winsor 化残差**：β 仍为 1.261、0.961、0.649、0.242，方向和衰减顺序不变。
3. **逐事件剔除**：斜率范围分别为 [0.955, 1.925]、[0.658, 1.344]、[0.368, 0.968]、[0.240, 0.349]，没有单个 episode 改变方向。事件级表和三项检查见 [`results/deepening/formation_persistence_robustness.csv`](results/deepening/formation_persistence_robustness.csv)。

**机制判断与理论贡献。** F4 获得**稳健支持**：事件前 forecast error 状态持续性是后事件残差尾部形成过程的一部分。它属于“既有 forecast-error persistence/lag 理论扩展”——把通常的天气输入/负荷预测误差持续性扩展到 ERCO EIA-930 的联合湿热 episode 终止窗口。证据是统计性机制证据，不是天气冲击的因果中介；2019–2021 时间切片 β=.333、CI [−.144,.810]（n=10）精度不足，而 2023–2024 β=.897、CI [0.074,1.721]（n=9），所以不宣称所有年份样本外稳定。切片机器表见 [`results/deepening/formation_persistence_time_validation.csv`](results/deepening/formation_persistence_time_validation.csv)。

### F1：累计热惯性作为早期负向尾部主机制——稳健反证（限定范围）

**事前关键预测。** 若建筑热容/事件累积是“实际低于报告预测”的主要形成路径，则事件持续时间、累计露点超额或联合热湿负荷越大，`overprediction=-residual` 应越大。暴露变量只用事件结束前天气构造，避免后果变量泄漏。

**主分析与多重比较。** 对 19 个完整事件做精确秩置换检验；3 个暴露 × 4 个窗口作为一个机制家族做 Holm 校正。最初 6–12 小时的方向均与理论相反：

| 暴露 | 1–6 h ρ / Holm p | 1–12 h ρ / Holm p | 1–24 h ρ / Holm p | 25–48 h |
|---|---:|---:|---:|---:|
| 事件持续时间 | −.711 / .010 | −.714 / .010 | −.545 / .119 | −.003 / 1.000 |
| 累计露点超额 | −.712 / .012 | −.638 / .037 | −.561 / .104 | −.029 / 1.000 |
| 联合热湿负荷 | −.486 / .205 | −.493 / .205 | −.458 / .205 | .054 / 1.000 |

完整原始置换 p、暴露定义和所有窗口见 [`results/deepening/thermal_memory_refutation_main.csv`](results/deepening/thermal_memory_refutation_main.csv)。

**稳健性与反证标准。**

1. 将 overprediction 在 1%/99% 分位 winsor 化后，duration 的 1–6、1–12、1–24 小时 ρ 仍为 −.711、−.714、−.545，置换 p=.0010、.0005、.0204。
2. 逐事件剔除后，duration 相关在 1–6、1–12、1–24 小时的范围分别为 [−.848,−.666]、[−.834,−.678]、[−.644,−.474]，全部保持负向。
3. 绝对误差阶段审计显示 1–6 小时比 7–12 小时高 626.4 MW（95% bootstrap CI [311.2,988.0]，t p=.0022；winsor 后 +510.3 MW，t p=.0007），说明确实存在恢复脉冲，但它不能被解释为“累计暴露越大，负向 over-prediction 越大”。阶段表见 [`results/deepening/formation_phase_profile.csv`](results/deepening/formation_phase_profile.csv)。

因此这不是普通“不显著”：在测量有效、方向预测明确、Holm 校正后仍通过、winsor 和逐事件剔除均反向的条件下，累计热/湿暴露作为**早期 6–12 小时负向尾部的单一主机制受到稳健反证**。这是“理论边界识别/有限度的理论修正挑战”：热惯性可能解释绝对误差脉冲或其他未观测热状态，但不能在本样本中解释该 signed tail 的强度梯度。1–24 小时方向一致但家族校正后不再达到 5%，25–48 小时接近零且不稳定，均不外推为反证。结果见 [`results/deepening/thermal_memory_refutation_robustness.csv`](results/deepening/thermal_memory_refutation_robustness.csv)。

### F2：湿度/潜热热应激——与 F1 一致的早期稳健反证

F2 使用累计露点超额和 joint heat–moisture load 作为潜热通道代理。累计露点超额在最初 6–12 小时的 ρ=−.712/−.638，Holm p=.012/.037；winsor 和逐事件剔除仍为负。联合负荷的未校正 p 在 1–6/1–12 小时为 .036/.034，但 Holm p=.205，因此只作为方向线索，不把它写成独立确认。

判定为：F2 在当前 ERCO/NOAA 测量下对早期负向尾部受到**部分稳健反证**（最直接的 dew-point excess 通过家族校正），但不能据此否定湿度对实际负荷水平或绝对误差脉冲的其他作用。该候选的完整失败/边界结果均保留在同一反证表中，而不是删除不支持的窗口。

### F3：空间代表性/天气异质性——暂不可检验

五站 `station_count` 在 19 个完整事件窗口中恒为 5，且没有 ERCOT weather-zone 负荷权重或 forecast-vintage。虽然可以从原始 NOAA 文件重构站点 IQR，但没有空间化预测对象就无法把站点离散度区分为代表性错配、真实系统天气差异或测量噪声。因此 F3 不是“未获支持”或“反证”，而是**暂不可检验**；审计见 [`results/deepening/spatial_mismatch_audit.json`](results/deepening/spatial_mismatch_audit.json)，所需下一步数据为 weather-zone forecast 和 zone-load 权重。

### 形成机制小结与理论贡献

形成机制类型满足好结果要求：F4 提供稳健支持，F1/F2 对关键早期预测提供稳健反证，F3 明确标记暂不可检验。综合起来，较可信的过程是“事件结束时既有 forecast-state/bias 沿恢复曲线持续”，而不是“事件持续越久，负向 over-prediction 必然越大”。这把理论贡献从一般的热浪滞后改为更窄、更可检验的 forecast-error state persistence，并识别了热惯性/潜热解释的时间与符号边界。

## 五、现象缓解机制识别

### B1：事件条件化 ECRRE 校准——情境化支持而非普遍 OOS 结论

**机制路径。** ECRRE 将事件相对小时、事件类型、天气松弛量和事件前基线组合为 OOF 校准器；把 `ecrre_pred` 加回报告预测后，校正残差为 `residual-ecrre_pred`。如果该算法是有效的缓解过程，校正后的绝对/平方误差应下降，尤其在恢复中后期。

**主分析。** 19 个 episode、912 个小时的完全 episode-grouped OOF 预测中，预先固定的 1–6 小时校正收益为：

- `gain_abs` = **+130.1 MW**，95% bootstrap CI [8.4, 250.5]，p_boot=.0355（t p=.0597）；
- `gain_sq` = **+509,857 MW²**，95% CI [129,357, 889,177]，p_boot=.0080（t p=.0209）。

阶段性 OOF 比较显示 ECRRE 的优势是有条件的，而非全面胜出：

| 阶段 | 相对方法 | MAE 差（经典方法 − ECRRE） | 95% CI | p_boot |
|---|---|---:|---:|---:|
| 1–6 h | EventTypeRelativeProfile | +156.7 MW | [7.1,305.6] | .0378 |
| 1–6 h | RelativeHourProfile | +156.7 MW | [9.7,304.2] | .0370 |
| 7–12 h | HistGradientBoosting | +121.6 MW | [29.3,237.9] | .0235 |
| 13–24 h | HistGradientBoosting | +121.6 MW | [20.5,214.0] | .0163 |
| 25–48 h | RandomForest | +51.6 MW | [6.4,95.5] | .0227 |
| 25–48 h | OLS | +209.5 MW | [91.4,335.5] | .0012 |

1–6 小时相对 RF 的差为 −31.8 MW（CI [−143.7,86.2]，p=.601），所以不能写成 ECRRE 全阶段优于最佳经典方法。完整阶段表见 [`results/deepening/ecrre_phase_comparison.csv`](results/deepening/ecrre_phase_comparison.csv)。

**稳健性分析。**

1. **替代短窗口**：1–3 小时 `gain_abs` +204.4 MW，CI [22.0,376.7]，p_boot=.0239；1–12 小时 +82.6 MW，CI [20.6,145.4]，p_boot=.0078。
2. **1%/99% winsor 化**：1–6 小时平方误差收益 +459,326 MW²，CI [116,680,805,142]，p_boot=.0086（t p=.0216）。
3. **逐事件剔除**：1–6 小时平方误差收益范围 +412,339 至 +594,190 MW²，19 个剔除结果均为正。机器表见 [`results/deepening/mitigation_ecrre.csv`](results/deepening/mitigation_ecrre.csv) 和 [`results/deepening/mitigation_ecrre_leave_one_out.csv`](results/deepening/mitigation_ecrre_leave_one_out.csv)。

**独立时间边界。** 最后 20% chronological holdout 只有 4 个事件；1–6 小时平方误差收益为 −44,656 MW²，CI [−738,299,701,619]，绝对误差收益 −33.8 MW，CI [−332.3,264.7]。因此 B1 只能判为**历史 episode-grouped OOF 内的情境化支持**，尚未获得普遍时间外缓解支持。该失败并非被隐藏，见 [`results/deepening/mitigation_ecrre_chronological.csv`](results/deepening/mitigation_ecrre_chronological.csv)。理论贡献是把 event-conditioned calibration 扩展到该终止窗口，并明确其时间外边界，而不是宣称实时运营因果收益。

### B2：快速天气冷却作为自然保护性因素——稳健反证（限定范围）

**事前预测与主模型。** B2 预测事件结束后温度/露点下降越快，后续冷却需求越快减弱，绝对误差应更小。因此保护性系数应为负。对 912 个小时估计 `abs_residual ~ cooling + event FE + relative-hour FE`，按 episode 聚类：

| 冷却测量 | 结果 | 系数 | 95% CI | p_cluster |
|---|---|---:|---:|---:|
| `cool_temp` | 绝对残差（MW） | **+88.3 MW/°C** | [14.0,162.6] | .0198 |
| `cool_combined` | 绝对残差（MW） | **+93.9 MW/单位** | [13.9,173.9] | .0214 |
| `cool_temp` | 平方残差（MW²） | +364,516 | [29,647,699,385] | .0329 |
| `cool_combined` | 平方残差（MW²） | +354,746 | [72,338,637,154] | .0138 |

两个主系数均为正，方向与“快速冷却保护”相反：在本回顾性样本中，骤降更像是预测转折/错配的标志，而不是自动减弱误差。

**稳健反证检查。**

1. **替代结果测量**：1–99% winsor 绝对残差后，`cool_temp` +82.8 MW/°C，CI [13.7,152.0]，p=.0189。
2. **联合控制**：加入原始露点变化和事件持续时间（事件固定效应吸收其事件内常数部分）后，温度下降系数 +92.9 MW/°C，CI [10.5,175.3]，p=.0271；露点变化本身 CI 跨零，未选择性解释。
3. **逐事件剔除**：19 个 leave-one-event-out 系数全部为正，范围 +67.1 至 +108.1 MW/°C；部分单次剔除 CI 跨零，但方向不反转。
4. **事件级替代窗口/置换**：以小时 3 冷却量预测早期（1–6）减晚期（25–48）的平方误差差，温度+露点联合冷却 ρ=.547、置换 p=.018；温度单独 ρ=.504、p=.030。小时 6 估计较宽，完整保留而不挑选显著结果。结果见 [`results/deepening/cooling_refutation.csv`](results/deepening/cooling_refutation.csv) 和 [`results/deepening/cooling_event_phase_contrast.csv`](results/deepening/cooling_event_phase_contrast.csv)。

1–24 或仅 1–6 小时的受限固定效应模型置信区间较宽，因此不把它们写成额外反证；完整窗口的主结果、winsor、联合控制和逐事件方向检查已经足以支持一个**限定范围的稳健反证**。这不是“降温有害”的因果命题，也不能推广到所有天气或所有负荷系统。

**机制判断与理论贡献。** B2 受到稳健反证：在该面板和 1–48 小时回顾性条件下，简单的“快速冷却自然缓解误差”预测不成立，甚至方向相反。它属于理论边界识别/有限度的理论修正：天气转折速度可能是模型错配标志，而不是保护性因素。B1 的 OOF 结果提供了一个可操作的算法缓解路径，但其 chronological 边界使其只能作为情境化支持。

### B3：真实需求响应/热储能——暂不可检验

文献中的随机需求响应和热储能实验支持削峰与 rebound suppression，但当前 EIA-930 字段没有户级/资源级 DR 事件、HVAC 状态或储能调度。实际检查了 ERCOT Public Data Access Portal、Load Resource/ERS 文档、NP3-108/NP3-107 入口和 2026 事件申报说明；可见资料是月度或资源层面，缺少与 19 个 episode 对齐的处理时间和强度。故 B3 标记**暂不可检验**，不是不显著、更不是反证。完整获取审计见 [`analysis/deepening/data_access_log.md`](analysis/deepening/data_access_log.md)。

### 缓解机制小结与理论贡献

缓解类型满足好结果要求：B2 对明确的保护性理论预测形成了多重稳健反证；B1 提供事件分组 OOF 内的算法缓解支持及清楚的时间外边界；B3 保留为暂不可检验。没有把 B1 的时间外失败或 B3 的数据缺失隐藏成成功。

## 六、综合理论判断与更新后的解释

把前序现象和本轮机制证据连起来，最简洁的更新模型是：

1. 复合湿热 episode 结束并不会让运营预测误差状态立即重置；事件前 residual bias 沿相对小时继续传导，并逐步衰减（F4）。
2. 绝对误差在最初 1–6 小时形成脉冲，但“事件越久/露点超额越大就越强地造成负向 over-prediction”的单一热惯性或潜热解释在最初 6–12 小时被稳健反向证据挑战（F1/F2）。这说明绝对误差恢复质量和 signed residual 方向不能混为一个机制。
3. 快速实现天气下降不是自动保护条件；它更可能标记突变和 forecast-state mismatch（B2 的限定反证）。
4. 事件条件化校准可以在历史 OOF 内降低误差，尤其是简单 profile 基线和 25–48 小时尾部（B1），但时间外样本太少且不稳定，不能称普遍实时缓解。

因此本轮理论贡献分类为：

| 机制 | 现象解释类型 | 理论贡献类型 | 证据边界 |
|---|---|---|---|
| F4 误差状态持续性 | 形成机制识别 | 既有 forecast-error persistence/lag 理论扩展 | 相关性、19 个完整 episode；非因果中介。 |
| F1 热惯性累计暴露 | 形成机制识别 | 早期符号/强度边界与有限度修正挑战 | 仅负向尾部的 1–6/1–12 h；不否定绝对误差脉冲或 25–48 h。 |
| F2 湿度潜热通道 | 形成机制识别 | 湿度遗漏理论在本对象上的边界识别 | dew excess 早期反证；joint load 校正后仅探索性。 |
| B1 ECRRE 校准 | 缓解机制识别 | 事件条件化预测校准的情境扩展 | OOF 内支持；chronological 4-event 留出失败/不精确。 |
| B2 快速冷却 | 缓解机制识别 | 简单自然保护性预测的边界/反证 | 1–48 h 固定效应与稳健方向；非因果、受样本范围限制。 |
| F3 空间错配、B3 DR/储能 | 形成/缓解候选 | 暂未形成理论贡献 | 缺少 zone weights、forecast vintage 或事件级干预数据。 |

## 七、可复现路径与完整结果清单

运行环境使用 `PYTHONNOUSERSITE=1 python3`（避免用户 site 的 NumPy/pandas ABI 冲突）：

```bash
PYTHONNOUSERSITE=1 python3 analysis/deepening/formation_analysis.py
PYTHONNOUSERSITE=1 python3 analysis/deepening/formation_phase_profile.py
PYTHONNOUSERSITE=1 python3 analysis/deepening/formation_time_validation.py
PYTHONNOUSERSITE=1 python3 analysis/deepening/mitigation_analysis.py
PYTHONNOUSERSITE=1 python3 -m py_compile analysis/deepening/*.py
```

计划与审计：

- [`analysis/deepening/research_plan.md`](analysis/deepening/research_plan.md)：候选、理论预测、事前判定、多重比较和追加轮次。
- [`analysis/deepening/formation_mechanism_notes.md`](analysis/deepening/formation_mechanism_notes.md)：形成机制摘要与反证边界。
- [`analysis/deepening/data_access_log.md`](analysis/deepening/data_access_log.md)：DR/储能数据获取尝试与暂不可检验原因。
- [`data_inventory.md`](data_inventory.md)：新增机制变量、来源、A–F 分类、覆盖、处理和局限。

形成机制机器表：

- [`results/deepening/formation_mechanism_event.csv`](results/deepening/formation_mechanism_event.csv)
- [`results/deepening/formation_persistence_main.csv`](results/deepening/formation_persistence_main.csv)
- [`results/deepening/formation_persistence_robustness.csv`](results/deepening/formation_persistence_robustness.csv)
- [`results/deepening/formation_persistence_time_validation.csv`](results/deepening/formation_persistence_time_validation.csv)
- [`results/deepening/formation_phase_profile.csv`](results/deepening/formation_phase_profile.csv)
- [`results/deepening/thermal_memory_refutation_main.csv`](results/deepening/thermal_memory_refutation_main.csv)
- [`results/deepening/thermal_memory_refutation_robustness.csv`](results/deepening/thermal_memory_refutation_robustness.csv)
- [`results/deepening/spatial_mismatch_audit.json`](results/deepening/spatial_mismatch_audit.json)

缓解机制机器表：

- [`results/deepening/mitigation_ecrre.csv`](results/deepening/mitigation_ecrre.csv)
- [`results/deepening/ecrre_phase_comparison.csv`](results/deepening/ecrre_phase_comparison.csv)
- [`results/deepening/mitigation_ecrre_leave_one_out.csv`](results/deepening/mitigation_ecrre_leave_one_out.csv)
- [`results/deepening/mitigation_ecrre_chronological.csv`](results/deepening/mitigation_ecrre_chronological.csv)
- [`results/deepening/cooling_refutation.csv`](results/deepening/cooling_refutation.csv)
- [`results/deepening/cooling_event_phase_contrast.csv`](results/deepening/cooling_event_phase_contrast.csv)

## 八、参考文献（Harvard 格式）

Fay, D. and Ringwood, J.V. (2010) ‘On the influence of weather forecast errors in short-term load forecasting models’, *IEEE Transactions on Power Systems*, 25(3), pp. 1751–1758. DOI: [10.1109/TPWRS.2009.2038704](https://doi.org/10.1109/TPWRS.2009.2038704). 开放作者稿：[Maynooth repository](https://mural.maynoothuniversity.ie/id/eprint/3618/1/JR_On_the_influence.pdf).

Maia-Silva, D., Kumar, R. and Nateghi, R. (2020) ‘The critical role of humidity in modeling summer electricity demand across the United States’, *Nature Communications*, 11, 1686. DOI: [10.1038/s41467-020-15393-8](https://doi.org/10.1038/s41467-020-15393-8).

Meng, Q., Gao, T., Zhang, X. et al. (2023) ‘Load rebound suppression strategy and demand response potential of thermal storage HVAC systems: An experimental and simulation study’, *Journal of Energy Storage*, 73, 108872. DOI: [10.1016/j.est.2023.108872](https://doi.org/10.1016/j.est.2023.108872).

Niu, Y., Pei, Y., Yu, J. and Yang, Z. (2025) ‘Multivariate power load forecasting model considering meteorological feature-load dynamic forward lag and turning points’, *IEEE Transactions on Smart Grid*, 17(3), pp. 2490–2505. DOI: [10.1109/TSG.2025.3642111](https://doi.org/10.1109/TSG.2025.3642111).

Rastogi, D. et al. (2021) ‘The role of humidity in determining future electricity demand in the southeastern United States’, *Environmental Research Letters*, 16, 114017. DOI: [10.1088/1748-9326/ac2fdf](https://doi.org/10.1088/1748-9326/ac2fdf).

Tang, R. and Wang, S. (2019) ‘Model predictive control for thermal energy storage and thermal comfort optimization of building demand response in smart grids’, *Applied Energy*, 242, pp. 873–882. 作者公开稿：[PolyU repository](https://ira.lib.polyu.edu.hk/bitstream/10397/95385/1/Model_Predictive_Control.pdf).

Taylor, J.W. and Buizza, R. (2003) ‘Using weather ensemble predictions in electricity demand forecasting’, *International Journal of Forecasting*, 19(1), pp. 57–70. DOI: [10.1016/S0169-2070(01)00123-6](https://doi.org/10.1016/S0169-2070(01)00123-6).

Wang, J. and Bielicki, J.M. (2018) ‘Acclimation and the response of hourly electricity loads to meteorological variables’, *Energy*, 142, pp. 473–485. DOI: [10.1016/j.energy.2017.10.037](https://doi.org/10.1016/j.energy.2017.10.037).

Wang, Z., Lu, B., Wang, B. et al. (2023) ‘Incentive based emergency demand response effectively reduces peak load during heatwave without harm to vulnerable groups’, *Nature Communications*, 14, 6202. DOI: [10.1038/s41467-023-41970-8](https://doi.org/10.1038/s41467-023-41970-8); open article [Nature Communications](https://www.nature.com/articles/s41467-023-41970-8).

## 九、最终边界

本轮支持的是“联合湿热 episode 结束后的误差恢复质量尾部由既有 forecast-error 状态持续性部分形成；简单累计热/湿暴露和快速自然冷却并不能分别解释或缓解早期 signed tail；事件条件化校准在历史 OOF 中具有阶段性缓解作用”。不能声称天气造成残差、热惯性不存在、快速降温在所有情境下有害、ECRRE 已证明实时运营收益，或 DR/储能机制已被检验。所有普通不显著、样本外失败、暂不可检验候选和未校正多重比较结果均已保留并明确标注。



