# 论文复现检查记录

## 检查依据与运行环境

依据是工作区的 `paper/main.tex` 和 `paper/supplementary_material.tex`。原样保存的参考源文件和 PDF 位于 [results/manuscript/](results/manuscript/)。论文包只含绘图样本与研究记录，原始数据、逐小时模型预测和分析结果来自与其对应的研究目录 `extreme_environment_power_load_codex56_fast_20261124_191740`。归档绘图源 CSV 与该研究目录的结果槽位交叉核对；归档说明中保留了旧路径，实际复现使用本仓库路径。

复跑环境为 Linux、Python 3.12.3，直接依赖见 [requirements.txt](requirements.txt)，使用 Noto Sans CJK SC 和 Agg。每个阶段在仓库内执行，使用仓库内缓存、临时目录和输出目录。通过 `python -B -m pip check`。原始论文、归档数据和既有数值使用复制件。对照图件时查验绘制的统计行、刻度标签、区间和数据符号，图件字体排版可随 Matplotlib 版本略变。两份参考 TeX 均已用 XeLaTeX 编译，编译产物放在 `results/reproduced/manuscript/`。

下表的命令简称 `reproduce <stage>` 代表从仓库根目录执行 `python -B code/reproduce.py <stage>`。表中的 `archived/` 和 `reproduced/` 分别相对于 `results/archived/` 和 `results/reproduced/`。状态按检查对象给出。“仅整理未重跑”包括比较、消融和时间留出拟合的归档行，即使它们已用于制表或绘图。“因缺少条件未能检查”表示复现所需的输入或记录未归档。

## 数据、方法及论文表格

| 论文位置 | 仓库输入与代码 | 运行命令 | 结果位置 | 状态与差异 |
|---|---|---|---|---|
| 正文 §3.1，负荷、天气与事件样本 | `data/raw/`、`data/raw_manifest.csv`、`code/raw_inputs.py`、`code/data_build_fallback.py` | `reproduce verify-data`、`reproduce build-data` | `reproduced/data/` | **已运行且一致**。43 份输入摘要一致。三个重建 CSV 与 `data/processed/` 同名文件逐字节一致。52,601 个本地负荷小时、52,590 个天气匹配小时，严格规则五小时，P90/P75 33.88/20.90 °C，35 个候选、19 个完整窗口、912 小时。逐站选取规则与文字的差异见下文。 |
| 正文 §3.1、§4.2 的替代阈值计数 | `data/processed/erco_hourly_full.csv`、`code/positive_spec_analysis.py` | `reproduce alternative` | `reproduced/recovery/positive_spec/compound_events.csv`、`manifest.json` | **已运行且一致**。P80/P70 为 31.56/20.56 °C，61 个候选，14 个完整 48 小时窗口。训练期阈值为 31.24/20.48 °C。 |
| 正文 §3.3、表 1、§4.1 和摘要的 RQ1 指标 | `data/processed/erco_event_hourly.csv`、`code/method_benchmark.py`、`archived/method/method_predictions_oof.csv`、`event_splits.csv` | 无训练命令。表格读取归档用 `reproduce tables` | `archived/method/method_benchmark.csv`、`reproduced/tables/table_1.csv` | **仅整理未重跑**。保留 ECRRE 及全部六种基准。正文显示的 ECRRE MAE 940.25 MW、RMSE 1302.86 MW、R² 0.0391、符号准确率 0.5757 与归档显示值吻合。 |
| 补充表 S1 的全窗配对比较和时间留出 | `code/method_benchmark.py`、`archived/method/method_pairwise_bootstrap.csv`、`method_time_holdout.csv` | 无重新比较或拟合。表格读取归档用 `reproduce tables` | `reproduced/tables/table_S1_pairwise.csv`、`table_S1_holdout.csv` | **仅整理未重跑**。相对 RF 的优势 41.59 MW，14/19 个事件，显著的 bootstrap 与不显著的符号检验均保留。时间留出 192 小时，MAE 排序为 OLS 811.34、RF 838.69、ECRRE 848.20 MW。 |
| 正文表 2、补充表 S2，消融 | `code/method_benchmark.py`、`archived/method/ablation_results.csv`、`ablation_summary.csv`、`method_predictions_oof.csv` | 无重新拟合。显示已整理的合并汇总用 `reproduce tables` | `archived/method/ablation_pooled_from_saved_folds.csv`、`reproduced/tables/table_2.csv`、`table_S2.csv` | **仅整理未重跑**。959.46 MW 来自五折等权均值。按 192、192、192、192、144 小时加权，并用保存的观测总离差平方和重建合并 R²，得到论文的 940.25、967.54、941.45、941.79 MW 与全部显示指标。+27.30/+1.21/+1.55 由未取整的 MAE 算出。归档没有三项消融的逐小时预测。 |
| 补充表 S3、正文 §4.2 的有符号残差 | `data/processed/erco_hourly_full.csv`、`code/main_analysis.py`、`code/paper_tables.py` | `reproduce recovery-main`、`reproduce tables` | `reproduced/recovery/main_fixed/`、`reproduced/tables/table_S3.csv` 前五行 | **已运行且一致**。19 个事件、73 个控制，匹配估计 −55.08 MW、−1321.97 MWh、−77.39 MW。相对基线的 −467.19 和 −717.39 MW 及其 t 区间均一致。制表入口使用归档抽样顺序。 |
| 补充表 S3、正文 §4.2 的绝对误差 | `data/processed/erco_hourly_full.csv`、`code/positive_spec_analysis.py`、`code/paper_tables.py` | `reproduce alternative`、`reproduce tables` | `reproduced/recovery/positive_spec/effects.csv`、`reproduced/tables/table_S3.csv` 最后两行 | **已运行且一致**。相对匹配非事件 +764.68 MW，区间 [263.01, 1289.92]，bootstrap p=0.003。相对基线 +1164.20 MW，t 检验 p=0.00256。 |
| 补充表 S4、正文 §4.2 的稳健性和切片 | `data/processed/erco_hourly_full.csv`、`code/positive_spec_analysis.py`、`code/paper_tables.py` | `reproduce alternative`、`reproduce tables` | `reproduced/recovery/positive_spec*/`、`reproduced/tables/table_S4.csv` | **已运行且一致**。13 行在论文显示精度一致。保留 P80/P65 非显著的 +442.10 MW、缩尾 +807.44 MW、站点筛选 +1024.58 MW。训练阈值的早期切片 p=0.10113，后期切片 +1584.64 MW、p=0.02321。切片使用事件前基线。 |
| 正文表 3、§4.3、补充表 S5 | `data/processed/*_feasible.csv`、`code/deepening/formation_mechanism.py`、`formation_time_validation.py`、`code/paper_tables.py` | `reproduce formation`、`reproduce tables` | `reproduced/mechanisms/formation_persistence_*.csv`、`reproduced/tables/table_3_persistence.csv`、`table_S5.csv` | **已运行且一致**。四窗口系数 1.610、1.150、0.745、0.295。早期 bootstrap 区间 [0.578, 2.621]，缩尾 1.261，逐事件范围 [0.955, 1.925]。时间切片 0.333、0.897，前者区间跨零。 |
| 正文表 3、§4.3、补充表 S6 | `data/processed/*_feasible.csv`、`code/deepening/formation_mechanism.py`、`code/paper_tables.py` | `reproduce formation`、`reproduce tables` | `reproduced/mechanisms/thermal_memory_refutation_*.csv`、`reproduced/tables/table_3_exposure.csv`、`table_S6.csv` | **已运行且一致**。12 行 Spearman、置换 p 和 Holm p 对齐。早期持续时间和露点 rho 为 −0.711 和 −0.712。联合暴露 −0.486、Holm p=0.20519，较晚结果和反向结果均保留。 |
| 补充表 S7 | `reproduced/data/erco_event_hourly.csv`、`code/paper_tables.py` | `reproduce build-data`、`reproduce tables` | `reproduced/tables/table_S7.csv`、`S7_by_event.csv` | **已运行且一致**。19 个 48 小时窗口的每小时站点数均为五，按窗口为 100%。 |
| 正文表 4、§4.4 和摘要，补充表 S8 的历史校准 | `archived/method/method_predictions_oof.csv`、`code/deepening/mitigation_analysis.py`、`code/paper_tables.py` | `reproduce mitigation`、`reproduce tables` | `reproduced/mechanisms/mitigation_ecrre*.csv`、`reproduced/tables/table_4_calibration.csv`、`table_S8_gains.csv`、`table_S8_tests.csv` | **已运行且一致**。12 条历史窗口配对统计和早期 t、符号检验一致；前 3 小时 +204.42 MW，前 6 小时 +130.08 MW、bootstrap p=0.0355、t p=0.0597、符号 p=0.1671。前 12 小时 +82.64 MW；晚窗 −17.31 MW，不显著。 |
| 正文表 4、§4.4、补充表 S8 的时间留出和阶段比较 | `archived/mechanisms/mitigation_ecrre_chronological.csv`、`ecrre_phase_comparison.csv`、`code/paper_tables.py` | 读取已有统计用 `reproduce tables` | `reproduced/tables/table_S8_gains.csv` 最后两行、`table_S8_phase.csv` | **仅整理未重跑**。留出校准 −33.82 MW、−44655.53 MW²，均不显著。第 1–6 小时对 RF 的优势 −31.79 MW，p=0.6010。保留全部四阶段、六基准的历史表。 |
| 补充表 S8 时间留出的逐小时预测与拟合权重 | `archived/method/method_time_holdout.csv`、`archived/mechanisms/mitigation_chronological_method_metrics.csv` | 无 | 同左 | **因缺少条件未能检查**。原执行保存了汇总指标，未保存留出小时预测和序列化模型。正文表格和图仍可使用归档两行统计。 |
| 正文表 4、§4.4、补充表 S9 的自然冷却 | `data/processed/erco_event_hourly_feasible.csv`、`code/deepening/mitigation_analysis.py`、`code/paper_tables.py` | `reproduce mitigation`、`reproduce tables` | `reproduced/mechanisms/cooling_*.csv`、`reproduced/tables/table_4_cooling.csv`、`table_S9_*.csv` | **已运行且一致**。绝对误差主系数 +88.32 和 +93.94 MW/°C，平方误差相应系数及两条阶段置换行一致。露点控制系数 −19.42，p=0.8241。19 次剔除均正，范围 [67.06, 108.05] MW/°C。 |

## 论文图件

全部图件的原稿 PDF 位于 `archived/figures/`。底层数据、原配色和绘图入口来自论文包与归档。复跑生成的可编辑 Python 代码位于 `code/figures/`，并导出 PDF、SVG、PNG。下表的图形命令均在相应统计阶段后执行。

| 论文位置 | 输入与绘图代码 | 运行命令 | 结果位置 | 状态与差异 |
|---|---|---|---|---|
| 正文图 1 | `reproduced/recovery/main_fixed/event_profiles.csv`、`data/figure_inputs/rq2_recovery_profile.csv`、`code/figures/figure_recipes.py` | `reproduce recovery-main`、`reproduce figures` | `reproduced/figures/rq2_recovery_main.*`、同 stem 的 `reproduced/figure_inputs/` CSV | **已运行且一致**。三组各 48 小时的 144 行均值与事件间 SD 对齐。基线时点的文字差异见下文。 |
| 正文图 2 | `reproduced/mechanisms/formation_persistence_main.csv`、`data/figure_inputs/rq3_persistence_main.csv`、`code/figures/figure_recipes.py` | `reproduce formation`、`reproduce figures` | `reproduced/figures/rq3_persistence_main.*` | **已运行且一致**。四窗口的系数、聚类区间和 p。 |
| 正文图 3 | `reproduced/mechanisms/mitigation_ecrre.csv`、`data/figure_inputs/rq4_calibration_abs.csv`、`code/figures/figure_recipes.py` | `reproduce mitigation`、`reproduce figures` | `reproduced/figures/rq4_calibration_main.*` | **已运行且一致**。六窗口绝对误差收益和区间，保留跨零和负点估计。 |
| 补充图 S1 | `reproduced/recovery/positive_spec/robustness.csv`、`data/figure_inputs/rq2_robustness_abs.csv`、`code/figures/figure_recipes.py` | `reproduce alternative`、`reproduce figures` | `reproduced/figures/rq2_robustness_abs.*` | **已运行且一致**。五种测量规格的点、区间和标注。 |
| 补充图 S2 | `reproduced/recovery/positive_spec/independent_validation.csv`、`data/figure_inputs/rq2_validation_abs.csv`、`code/figures/figure_recipes.py` | `reproduce alternative`、`reproduce figures` | `reproduced/figures/rq2_validation_abs.*` | **已运行但不一致**（口径）。四个点、n 和 p 数值一致。原图与图注写相对匹配非事件，代码用事件前基线单样本检验。复绘保留原图文字并注明出处。 |
| 补充图 S3 | `reproduced/mechanisms/formation_persistence_time_validation.csv`、`data/figure_inputs/rq3_persistence_validation.csv`、`code/figures/figure_recipes.py` | `reproduce formation`、`reproduce figures` | `reproduced/figures/rq3_persistence_validation.*` | **已运行且一致**。两个时间切片的 1–24 小时传导系数、区间和 p。 |
| 补充图 S4 | `reproduced/mechanisms/thermal_memory_refutation_main.csv`、`data/figure_inputs/rq3_thermal_refutation.csv`、`code/figures/figure_recipes.py` | `reproduce formation`、`reproduce figures` | `reproduced/figures/rq3_thermal_refutation.*` | **已运行且一致**。三种暴露、四窗口的相关曲线一致。 |
| 补充图 S5 历史点及绘图 | `reproduced/mechanisms/mitigation_ecrre.csv`、`archived/mechanisms/mitigation_ecrre_chronological.csv`、`code/figures/figure_recipes.py` | `reproduce mitigation`、`reproduce figures` | `reproduced/figures/rq4_calibration_validation.*` | **已运行且一致**。历史点和区间复算。时间留出点 **仅整理未重跑**，制图读取已有值。 |
| 补充图 S6 | `reproduced/mechanisms/cooling_refutation.csv`、`data/figure_inputs/rq4_cooling_abs.csv`、`code/figures/figure_recipes.py` | `reproduce mitigation`、`reproduce figures` | `reproduced/figures/rq4_cooling_refutation.*` | **已运行且一致**。两主模型、两控制项的绝对误差系数与完整区间。 |
| 补充图 S7 绘图 | `archived/method/method_pairwise_bootstrap.csv`、`code/figures/localize_supplementary_figures.py` | `reproduce figures` | `reproduced/figure_inputs/s7_pairwise.csv`、`reproduced/figures/figure_S7.*` | **已运行且一致**（绘图）。五条配对点、区间、事件数和 p 均来自归档。配对模型比较 **仅整理未重跑**。 |
| 补充图 S8 | `archived/method/method_predictions_oof.csv`、`reproduced/mechanisms/mitigation_ecrre_leave_one_out.csv`、`code/figures/localize_supplementary_figures.py` | `reproduce mitigation`、`reproduce figures` | `reproduced/figure_inputs/s8_leave_one_out.csv`、`reproduced/figures/figure_S8.*` | **已运行且一致**。19 次剔除、每次 18 个事件，所有均值为正，范围 +412338.89 至 +594190.50 MW²。 |
| 补充图 S9 | `data/processed/erco_hourly_feasible.csv`、`code/feasible_grid_analysis.py`、`code/figures/localize_supplementary_figures.py` | `reproduce grid`、`reproduce figures` | `reproduced/recovery/grid/threshold_grid.csv`、`reproduced/figure_inputs/s9_threshold_grid.csv`、`reproduced/figures/figure_S9.*` | **已运行但不一致**（口径）。30 格原值、空白和 P90/P75 标记一致。左面板实际为相对基线变化，右面板计经基线筛选的候选，主格为 22；§3.1 未筛选候选清单为 35。 |

## 差异、估计口径与可再检查范围

- **表 S3 的 bootstrap 版本。** 直接执行现存 `main_analysis.py` 会在每列匹配统计后穿插单样本 bootstrap。它的后两项匹配区间分别为 [−12137.24, 8513.81] MWh、[−595.39, 423.74] MW，p 为 0.770、0.794，点估计相同。归档 `archived/recovery/main_fixed/main_effects.csv` 及表 S3 的区间为 [−11975.96, 9119.53] 和 [−584.28, 428.06]，p 为 0.799、0.786。从同一事件和控制行、相同种子与 2,000 次抽样按归档顺序独立复算，精确恢复显示值。通用入口结果仍原样保留在 `reproduced/recovery/main_fixed/main_effects.csv`，正式制表采用 `table_S3.csv`。该分支独立重抽事件窗口及控制窗口两组，P80/P70 的匹配分支使用事件级配对重抽。基线两项区间来自 t 推断。
- **基线窗口。** 正文 §3.1 写事件开始前 24 个有效非事件小时。图 1 和表 S3 的 P90/P75 有符号恢复代码以事件结束向前回看 24 小时、排除事件行，实际使用每事件 18–23 小时。数据构建与机制分析用事件开始前 24 个时钟小时内可用的非事件行，至少 18 小时。19 个事件中有 17 个基线不同。首个事件（2019-06-21）的两个存档值是 497.36 和 305.75 MW。同一图表各保留其归档口径。
- **切片和网格。** 图 S2 的数值来自 P80/P70 的 `one_sample`，包括 2019–2021 的 +1400.25 和 2023–2024 的 +1262.21 MW，计算的是事件内绝对误差变化。图 S9 来源 `make_events` 先执行至少 18 小时基线筛选，左图在相应窗口保持基线扣除，主格 1–24 小时为 −126.76 MW，不能和采用全窗口及不同基线的 S3 样本直接互换。阈值网格和训练阈值原有稀疏及空格均保留。
- **天气选择。** §3.1 写每站每小时选最后一条同时具备有效温度和露点的观测。实际发布快照的构建器排除两值均空的行，再按字段取末次非空值；它解码缺测哨兵并保留原始质量字段，没有以质量码另行筛除。上述复跑核查的是已使用的快照构建。
- **RQ1 实现描述。** 正文 §3.3 的公式描述向总体相对小时统计量收缩，归档实现 `ECRRE._profile_fit` 使用训练残差的全局中位数（收缩常数 12）。此项从已存代码查得，**仅整理未重跑**。保存的时间留出预测指标用于记录跨期限制。
- **形成机制扩展。** 表 S6 可回算的三个暴露各四行一起进行 Holm 校正。正文预期中提到的其他温度暴露保留在事件级数据中。已有数值文件仅列持续时间的缩尾与逐事件相关结果。累计露点稳健性方向有研究记录文字，缺少该项独立数值输出或相同规格的执行分支，**因缺少条件未能检查**那项归档稳健性结论。相关主估计、未通过校正的结果及探索变量均如实保留。
- **数值精度。** `reproduce check` 逐项比较归档、复跑和参考 TeX，保存 `reproduced/numerical_checks.json`。机器表使用全精度，小数位和阈值以 TeX 为准，原始零值按论文需要显示为 `<0.001`。绝对和相对数值容差为 `1e-10`；冷却平方误差行的最大绝对浮点差约 `3.1e-9`，在百万 MW² 量级且显示位相同。图的几何与绘制数据对齐，PDF 二进制随渲染器、字体和版式变化。
- **未进入论文的研究分支。** `archived/recovery/`、`archived/mechanisms/` 和 `results/exploration/` 保留失败阈值、弱或反向关联及中间规格。研究记录列出的截断 NOAA 多年查询仅作当年审计备份，正式面板已由 30 个年度文件完整复跑。空间错配、需求响应与热储能候选缺空间负荷权重、天气预报版本或逐小时干预记录，属于 **因缺少条件未能检查**。相关数据需求见 `archived/mechanisms/spatial_mismatch_audit.json` 和 `results/exploration/data_access_log.md`。

## 交付完整性

- 数值检查覆盖 35 组 CSV、94 行可按列解析的 TeX 数值行及 12 幅图的三种导出格式。正文表 3、表 4 的文字综合表分别追溯到对应机制结果行。两份重编译稿与参考稿页数相同，正文 23 页，补充材料 9 页。
- 英文和中文 README 的章节、命令代码块、阶段顺序、相对路径和结论已经复核。Python 源文件通过语法检查。研究目录内没有软链接，构建缓存与过程日志从交付中清除。
- 对开始和结束时工作区 `paper/` 全部文件及 `source_paper.zip` 计算 SHA-256 并比较清单，结果一致。仓库包含实际副本与独立复跑输出。
