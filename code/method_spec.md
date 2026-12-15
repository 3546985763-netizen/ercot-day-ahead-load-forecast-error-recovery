# ECRRE 方法规格

## 研究难点

事件结束后的残差序列同时具有三种特征：同一事件的 48 小时内有强序列相关，不同 episode 的终止后曲线形状不同，且极端天气转折时偶发的遥测/预测异常值会拉动普通均值。逐行随机切分会泄漏同一事件的信息，单一全局模型又会把稀疏的终止后时段过度拟合。

## 新方法：Event-Conditioned Robust Recovery Ensemble（ECRRE）

对训练集中的每个 `(event_type, relative_hour)` 单元，先计算中位数 `m_{g,h}` 和样本数 `n_{g,h}`，再用全局中位数 `m_0` 做经验贝叶斯收缩：

\[
\tilde m_{g,h}=\frac{n_{g,h}m_{g,h}+\kappa m_0}{n_{g,h}+\kappa},\qquad \kappa=12.
\]

同时用带天气/日历/事件基线特征的随机森林学习非线性松弛量，并用绝对损失的 HistGradientBoosting 对遥测尖峰作小幅稳健校正。最终预测为

\[
\hat e_{i,h}=0.84\{w_{s,h}\hat e^{\rm RF}_{i,h}+(1-w_{s,h})\tilde m_{g,h}\}+0.16\hat e^{\rm HGB}_{i,h},
\]

其中 `s` 是 01--03、04--06、07--12、13--24、25--48 五个恢复阶段。`w_{s,h}` 不是用测试行调参，而是在每个外层训练折内对事件做 3 折 GroupKFold，比较 profile 与 RF 的阶段 MAE 后平滑映射到 0.08--0.92；样本少时向 0.5 收缩。固定 0.5 权重是动态门控消融。

因此，有足够的内层支持且 RF 在该阶段更准确时更多依赖天气/日历模型，否则回退到抗异常值的经验恢复曲线。所有 profile、门控、RF 和 HGB 都只在训练事件上估计。

## 比较与消融

统一使用 episode-grouped 5-fold OOF，以及最后 20% episode 的 chronological holdout。六种经典方法为：GlobalMean、RelativeHourProfile、EventTypeRelativeProfile、OLS、RandomForest、HistGradientBoosting。指标为 MAE、RMSE、R²、符号准确率和平均误差。

当前可行 P90×P75 事件窗口表有 19 个完整 episode（每个 48 小时、912 行）；严格 P95×P90 交集作为失败/稀疏敏感性保留，不把删失 episode 插值进训练。`load_data` 默认排除 `window_censored=True`，可用 `--include-censored` 重现包含删失窗口的敏感性。

消融版本：`ablate_profile`（去掉稳健 profile）、`ablate_weather`（去掉天气松弛特征）、`ablate_dynamic_gate`（固定 0.5 权重）；完整 `ECRRE_full` 与各版本使用相同折叠和参数。脚本还输出每个事件的 OOF 1–24h/25–48h 累计观测残差和 ECRRE 预测，供主分析使用。
