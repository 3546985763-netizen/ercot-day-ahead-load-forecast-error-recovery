# 复合湿热事件后日前负荷预测误差恢复

[English](readme.md)

本研究追踪 2019–2024 年 ERCOT 复合湿热事件结束后 48 小时内，已发布日前负荷预测的误差如何演变。研究分为四项。RQ1 评估事件条件化稳健恢复集成方法（ECRRE）。RQ2 测量有符号残差和早期绝对误差。RQ3 检验预测误差持续性与累计热湿暴露。RQ4 评估历史事件的校准收益及实况降温与预测误差的关系。

仓库提供冻结的原始与处理数据、分析代码、已有模型预测和统计表、论文源文件及可编辑图件。论文 PDF 包括[正文](results/manuscript/main.pdf)和[补充材料](results/manuscript/supplementary_material.pdf)。图表编号和报告数值以对应的中文 LaTeX 源文件为准。

## 1. 仓库结构

```text
data/
  raw/                    12 个 EIA ZIP、1 个 EIA 官方 CSV、30 个 NOAA CSV
  raw_manifest.csv        数据校验和、文件名及来源网址
  processed/              冻结的小时面板、事件和 48 小时窗口
  figure_inputs/          发表图件所用的绘图数据子集
  exploration/            历史严格阈值面板和数据构建审计
  README.md               数据引用、字段定义和单位
code/
  reproduce.py            复现入口
  raw_inputs.py           数据完整性校验和可选补下载
  data_build_fallback.py  从原始文件构建小时数据和事件
  main_analysis.py        有符号残差恢复和匹配控制
  feasible_grid_analysis.py, positive_spec_analysis.py, finalize_results.py
  method_benchmark.py, apply_ecrre.py, method_spec.md
  deepening/              持续性、暴露、校准和冷却分析
  figures/                可编辑绘图代码和渲染配置
  paper_tables.py, verify_results.py
  exploration/            历史分析实现
  README.md               参数、种子和模型划分说明
results/
  manuscript/             原样保留的 TeX、PDF 和结果说明
  archived/
    method/               折外预测、方法比较、消融和数据划分
    recovery/             历史主规格与敏感性分析结果
    mechanisms/           历史形成、缓解和时间留出统计
    figure_sources/       论文绘图来源 CSV 副本
    figures/              论文图件
  exploration/            早期、稀疏、不显著及替代规格
  reproduced/             复跑数据、统计、表格 CSV 和导出图件
requirements.txt
reproduction_report.md
```

## 2. 运行环境

在 Linux 和 Python 3.12.3 上使用 `requirements.txt` 所列版本运行了复现流程。绘制论文图件需要 Noto Sans CJK SC，Debian 和 Ubuntu 上的包名为 `fonts-noto-cjk`。无需 GPU、外部权重、R 或 MATLAB。数据、环境和复跑文件合计约需 1 GB 空间。统计步骤在 CPU 上需要数分钟。

从仓库根目录执行。

```bash
mkdir -p .runtime/tmp .runtime/pip .runtime/cache
export TMPDIR="$PWD/.runtime/tmp"
export PIP_CACHE_DIR="$PWD/.runtime/pip"
export XDG_CACHE_HOME="$PWD/.runtime/cache"
python3.12 -B -m venv .venv
source .venv/bin/activate
python -B -m pip --isolated install --index-url https://pypi.org/simple --cache-dir "$PIP_CACHE_DIR" -r requirements.txt
python -B -m pip check
```

分析流程无需 LaTeX。如需重新排版论文，请使用 XeLaTeX、TeX Live 的中文和 Fandol 字体，以及 TeX 文件导入的宏包。论文引用的原文件名在 `results/archived/figures/` 中可用。

如需使用原图排版参考稿，请执行以下命令。

```bash
mkdir -p .runtime/tex .runtime/texmf-var .runtime/texmf-config results/reproduced/manuscript
export TEXINPUTS="$PWD/results/archived/figures:"
export TEXMFVAR="$PWD/.runtime/texmf-var"
export TEXMFCONFIG="$PWD/.runtime/texmf-config"
for doc in main supplementary_material; do
  for pass in 1 2; do
    xelatex -interaction=nonstopmode -halt-on-error -output-directory=.runtime/tex "results/manuscript/$doc.tex" || exit
  done
  cp ".runtime/tex/$doc.pdf" results/reproduced/manuscript/
done
```

## 3. 数据准备与定义

`data/raw/` 已包含 2019–2024 年的研究快照。EIA-930 提供 `ERCO` 实际负荷和日前预测（MW）、本地和 UTC 小时结束时间，以及插补和调整字段。NOAA Global Surface Hourly 提供休斯顿（72243012960）、奥斯汀（72254013904）、达拉斯–沃思堡（72259003927）、圣安东尼奥（72253012921）和米德兰（72265023023）的气温与露点。构建脚本将 NOAA 时刻转换为美国中部时间并对齐 EIA 的小时结束键，将气温和露点解码为 °C，按可用站点取平均，并保留缺失天气。52,601 个负荷小时中有 52,590 个可匹配两项区域气象值。[数据指南](data/README.md)列明文件、下载地址、站点 ID、版本说明、字段定义及 EIA 和 NOAA 引用要求。

```bash
python -B code/raw_inputs.py
# Optional if an archived input is missing
python -B code/raw_inputs.py --download
```

主规格采用 5–10 月温度 P90（33.88 °C）和露点 P75（20.90 °C），要求连续至少两小时同时达标。P95/P90 仅得到五个共同超阈值小时。主规格得到 35 个候选事件和 19 个完整恢复窗口（912 小时）。P80/P70 替代规格（31.56/20.56 °C）得到 61 个候选事件和 14 个完整窗口。新的复合事件会截断恢复窗口，仅高温条件可出现在主复合事件恢复窗。训练阈值核验使用 2019–2022 年估计阈值。各规格的基线、控制窗口与筛选详见分析代码和报告。

有符号残差是实际负荷减报告预测，单位为 MW。过预测取残差的相反数，绝对误差取其绝对值，平方误差单位为 MW²。对小时残差求和的单位为 MWh。校准收益为正，表示把保存的残差预测加回报告预测后，误差下降。

## 4. 复现结果

```bash
python -B code/reproduce.py all
```

也可依照下列顺序单独执行各阶段。分析沿用原实验使用的 `data/processed/` 冻结版本，新增输出均写入 `results/reproduced/`。原始数据重建独立核对冻结输入，生成完整字段版本。归档中的 `_feasible` 文件保留了机制分析使用的字段结构。

| 命令 | 读取 | 在 `results/reproduced/` 下生成 |
|---|---|---|
| `python -B code/reproduce.py verify-data` | `data/raw_manifest.csv`、`data/raw/` | 在终端报告数据完整性 |
| `python -B code/reproduce.py build-data` | `data/raw/` | `data/` 中的小时融合面板、事件窗口、候选事件及构建统计 |
| `python -B code/reproduce.py recovery-main` | `data/processed/erco_hourly_full.csv` | `recovery/main_fixed/` 事件表、控制窗口、曲线和有符号残差稳健性 |
| `python -B code/reproduce.py grid` | `data/processed/erco_hourly_feasible.csv` | `recovery/grid/`、`recovery/grid_train/` 全暖季和训练阈值的敏感性结果 |
| `python -B code/reproduce.py alternative` | `data/processed/erco_hourly_full.csv` | `recovery/positive_spec/`、`recovery/positive_spec_train/` P80/P70 估计、稳健性和切片 |
| `python -B code/reproduce.py recovery-summary` | 复跑恢复分析、冻结的可行性面板和事件数据、已有方法产物 | `recovery/` 汇总结果，保留各规格和负面发现 |
| `python -B code/reproduce.py formation` | `data/processed/*_feasible.csv` | `mechanisms/formation_*.csv`、`mechanisms/thermal_*.csv` |
| `python -B code/reproduce.py mitigation` | 归档事件分组折外预测、时间留出与分阶段结果、可行事件小时 | `mechanisms/mitigation_*.csv`、`mechanisms/cooling_*.csv` |
| `python -B code/reproduce.py tables` | 复跑数据和统计结果、冻结的 RQ1 及留出表 | `tables/table_*.csv`、站点覆盖与仅高温比较 |
| `python -B code/reproduce.py figures` | 复跑统计和已有模型结果 | `figure_inputs/` CSV 和 `figures/` PDF、SVG、PNG |
| `python -B code/reproduce.py check` | 全精度输出、归档来源和 TeX 表格 | `numerical_checks.json` |

## 5. 论文图表对应关系

下表的输出路径相对于 `results/reproduced/`。[复现检查记录](reproduction_report.md)逐项列出归档输入和执行命令。全精度 CSV 保留不确定性和原始 p 值，表格显示精度以对应 TeX 为准。

| 论文位置 | 结果与行定位 |
|---|---|
| §3.1、表 S7 | `data/build_summary_fallback.json`、`tables/table_S7.csv`、`tables/S7_by_event.csv`。19 个完整事件，全部覆盖五站。 |
| 表 1、表 S1、图 S7 | `tables/table_1.csv`、`tables/table_S1_*.csv`、`figures/figure_S7.*`。归档事件分组 MAE 为 940.25 MW，比随机森林低 41.59 MW。时间留出 ECRRE MAE 为 848.20 MW。 |
| 表 2、表 S2 | `tables/table_2.csv`、`tables/table_S2.csv`。按归档折汇总得到的 MAE 增量为 +27.30、+1.21、+1.55 MW。 |
| 图 1、表 S3 | `figures/rq2_recovery_main.*`、`tables/table_S3.csv`。匹配差值 −55.08 和 −77.39 MW 均不显著。较晚窗口相对基线差值为 −717.39 MW。P80/P70 的前期绝对误差较匹配窗口增加 +764.68 MW。 |
| 图 S1、S2、S9、表 S4 | `figures/rq2_robustness_abs.*`、`figures/rq2_validation_abs.*`、`figures/figure_S9.*`、`tables/table_S4.csv`。按各条目对应的阈值、基线和样本范围解读。 |
| 图 2、图 S3、表 S5 | `figures/rq3_persistence_main.*`、`figures/rq3_persistence_validation.*`、`tables/table_S5.csv`。第 1–6 小时系数 1.610，第 25–48 小时为 0.295。 |
| 表 3、图 S4、表 S6 | `tables/table_3_*.csv`、`figures/rq3_thermal_refutation.*`、`tables/table_S6.csv`。早期持续时间与累计露点超额的 rho 为 −0.711 和 −0.712。联合暴露保留为探索性分析。 |
| 图 3、图 S5、S8、表 S8 | `figures/rq4_calibration_main.*`、`figures/rq4_calibration_validation.*`、`figures/figure_S8.*`、`tables/table_S8_*.csv`。第 1–3 小时收益 +204.42 MW，时间留出第 1–6 小时收益 −33.82 MW。 |
| 表 4、图 S6、表 S9 | `tables/table_4_*.csv`、`figures/rq4_cooling_refutation.*`、`tables/table_S9_*.csv`。气温下降与绝对误差的系数为 +88.32 MW/°C。控制模型中的露点变化系数为负，区间较宽。 |

## 6. ECRRE 和检查范围

`code/method_benchmark.py` 和 `code/method_spec.md` 记录 ECRRE、六种经典基准和三项消融。事件类型曲线与相对小时曲线的四项汇总指标相同，因此论文展示五种基准。`results/archived/method/event_splits.csv` 记录 19 个事件的五折测试划分与四事件时间留出。该目录也保存每种方法的 912 小时折外预测、基准汇总、bootstrap 表、逐折消融及合并指标。[分析参数说明](code/README.md)记录种子、汇总公式和模型参数。

本轮沿用 RQ1、时间留出模型拟合及分阶段方法比较的已有结果。复现流程不执行模型训练、方法比较或消融。RQ4 读取已有的分组折外预测，重新计算历史校准推断。研究归档没有逐小时留出预测或拟合模型权重，时间留出统计沿用归档值。

## 7. 检查结果与限制

用原始数据重建的三个完整字段 CSV 与冻结版本一致。复跑结果在论文所示精度下对齐数值表，并用底层结果数据生成了 12 幅图。Matplotlib 版本可能造成少量图件版式和字体差异。[复现检查记录](reproduction_report.md)分别记录各表、各图和方法归档部分的检查状态。

有几处实现细节会影响解读。通用有符号残差脚本插入了额外 bootstrap 抽样，论文制表入口采用归档中的抽样顺序。有符号恢复分析的基线回看从事件结束时点向前 24 小时，而论文描述的是事件开始前的回看窗口。图 S2 标为相对匹配控制，但数值来自相对事件前基线的单样本检验。图 S9 使用减去基线后的残差，且只统计满足基线筛选的候选事件，主阈值网格格点为 22，原始候选事件清单为 35。报告也记录了 NOAA 分字段观测选择与 ECRRE 的总体收缩目标。

这些估计描述小样本历史事件在实况天气条件下的关联。仓库同时保留历史事件早期校准收益和不显著的负向时间留出收益。研究代码和论文的许可未随材料提供。上游数据的引用与使用要求见数据指南。
