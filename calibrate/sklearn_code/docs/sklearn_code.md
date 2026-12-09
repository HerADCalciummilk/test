# 算法参数清单

本项目框架（`SklearnCal`）内置的回归 / 分类模型训练与特征工程说明。

## 算法原理

`SklearnCal` 对规范站点表（`pandas.DataFrame`，含 `level/time/dtime/id/lon/lat`）做单表监督学习：

1. **特征**：按 `feature_cols` 取列；可选 `feat_model`（`pca` / `standard_scaler`）经 `feat_kwargs` 拟合后变换特征。
2. **训练**（`mode="train"`）：剔除目标或任一侧特征为 `-9999`/NaN 的行；拟合 `Pipeline(特征步, 估计器)` 并缓存到 `estimator`。有效样本 `<2` 时返回 `None`。
3. **推理**（`mode="predict"`）：用缓存或传入的 `estimator` 预测；回归写 float32 连续值，分类写类别标签；特征缺测行不出现在输出中。
4. **任务类型**：由估计器 `is_classifier` 自动区分回归与分类，无需额外开关。

## 参数说明

### `SklearnCal` 与 CLI（`resource/conf.ini`）

| 参数 | 类型 | 含义 |
|------|------|------|
| `model` | str | 估计器名或类；默认 `linear` |
| `model_kwargs` | dict | 估计器超参字典；默认 `{}` |
| `feat_model` | str | 可选 `pca` / `standard_scaler`；默认空 |
| `feat_kwargs` | dict | 特征步超参字典；默认 `{}` |
| `feature_cols` | list | 训练与预测特征列；默认 ini 列表 |
| `target_col` | str | 训练目标列；默认 `TEM` |
| `data_name` | str | 预测结果列名；默认 `TEM_pred` |
| `mode` | str | `process(..., mode=)` 内指定 `train` / `predict` |
| `retrain` | bool | 是否忽略已存模型重训；默认 false |

下文为各 sklearn 估计器构造参数的完整清单。

- 特征工程参数经 `feat_kwargs` 字典传入；
- 模型训练参数经 `model_kwargs` 字典传入；
- 回归 / 分类算法名统一登记在映射表 `AVAILABLE_MODELS` 中，任务类型由估计器自动判定（`is_classifier`），无需额外参数；
- 调用时可直接写算法名字符串（见下方映射表），也可直接传 sklearn 类 / 实例；
- 训练与推理统一由 `SklearnCal.process(df, ..., mode=...)` 调度，统一站点 `pd.DataFrame` 输入：
  - `mode="train"`：须显式指定 `feature_cols` 与 `target_col`，训练数据为**单表**（特征列 + 目标列），拟合**单个全局估计器**并缓存；
  - `mode="predict"`：须显式指定 `feature_cols`，使用缓存模型或初始化时传入的 `estimator`，输出维度列 + 预测列；回归输出 float32 连续值，分类输出类别标签（训练标签为整数或字符串皆可）；
- 缺测（`-9999.0`/NaN）样本在 `process` 内部剔除：训练时目标或任一特征缺测的行不参与拟合，有效样本 <2 时训练返回 `None`；推理时特征缺测的行不出现在输出中。

官方文档入口（按类）：`https://scikit-learn.org/1.5/modules/generated/<类全名>.html`

## 运行示例

```python
from calibrate.sklearn_code.src.sklearn_plugin import SklearnCal

# 训练：init 配置算法与参数，process 执行训练
cal = SklearnCal(
    model="linear", model_kwargs={},
    feat_model="pca", feat_kwargs={"n_components": 4},
)
estimator = cal.process(train_df, feature_cols=["f0", "f1"], target_col="TEM", mode="train")

# 推理：同一实例可直接预测；部署时也可 joblib.load 后传入 estimator
prediction_df = cal.process(predict_df, feature_cols=["f0", "f1"], mode="predict", data_name="TEM_pred")

# 分类：选分类器算法名即可，任务类型自动判定
clf = SklearnCal(model="logistic", model_kwargs={"max_iter": 500})
clf.process(train_df, feature_cols=["f0", "f1"], target_col="rain_flag", mode="train")
label_df = clf.process(predict_df, feature_cols=["f0", "f1"], mode="predict", data_name="rain_pred")
```

## 算法名映射


| 算法名                     | 对应 sklearn 类          | 任务类型（自动判定） | 参数入口       |
| -------------------------- | ------------------------ | -------------------- | -------------- |
| `linear`                   | `LinearRegression`       | 回归                 | `model_kwargs` |
| `random_forest`            | `RandomForestRegressor`  | 回归                 | `model_kwargs` |
| `bayesian`                 | `BayesianRidge`          | 回归                 | `model_kwargs` |
| `logistic`                 | `LogisticRegression`     | 分类                 | `model_kwargs` |
| `random_forest_classifier` | `RandomForestClassifier` | 分类                 | `model_kwargs` |
| `svc`                      | `SVC`                    | 分类                 | `model_kwargs` |
| `pca`                      | `PCA`                    | 特征工程             | `feat_kwargs`  |
| `standard_scaler`          | `StandardScaler`         | 特征工程             | `feat_kwargs`  |

---

## 一、特征工程 — feat_kwargs

### `sklearn.decomposition.PCA`

主成分分析（特征降维，对全部有效样本拟合）。`n_components` 为保留主成分个数。

官方文档：[sklearn.decomposition.PCA](https://scikit-learn.org/1.5/modules/generated/sklearn.decomposition.PCA.html)


| Parameter                    | Type                                                        | Default  | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ---------------------------- | ----------------------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `n_components`               | int, float or 'mle'                                         | `None`   | Number of components to keep. If not set, all components are kept:`n_components == min(n_samples, n_features)`. If `'mle'` and `svd_solver == 'full'`, Minka's MLE is used to guess the dimension. If `0 < n_components < 1` and `svd_solver == 'full'`, select the number such that the explained variance exceeds the percentage. If `svd_solver == 'arpack'`, must be strictly less than `min(n_features, n_samples)`. Hence the `None` case results in `n_components == min(n_samples, n_features) - 1`. |
| `copy`                       | bool                                                        | `True`   | If False, data passed to fit are overwritten; use`fit_transform(X)` instead.                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `whiten`                     | bool                                                        | `False`  | When True, the`components_` vectors are multiplied by sqrt(n_samples) and divided by the singular values to ensure uncorrelated outputs with unit component-wise variances. Whitening removes some information but can sometimes improve the predictive accuracy of downstream estimators.                                                                                                                                                                                                                   |
| `svd_solver`                 | {'auto', 'full', 'covariance_eigh', 'arpack', 'randomized'} | `'auto'` | Solver selection: 'auto' picks by a policy based on`X.shape` and `n_components`; 'full' runs exact full SVD via LAPACK; 'covariance_eigh' precomputes the covariance and is efficient for `n_samples >> n_features`; 'arpack' runs truncated SVD (requires `0 < n_components < min(X.shape)`); 'randomized' runs randomized SVD.                                                                                                                                                                             |
| `tol`                        | float                                                       | `0.0`    | Tolerance for singular values computed by`svd_solver == 'arpack'`. Must be in `[0.0, infinity)`.                                                                                                                                                                                                                                                                                                                                                                                                             |
| `iterated_power`             | int or 'auto'                                               | `'auto'` | Number of iterations for the power method computed by`svd_solver == 'randomized'`. Must be in `[0, infinity)`.                                                                                                                                                                                                                                                                                                                                                                                               |
| `n_oversamples`              | int                                                         | `10`     | Only relevant when`svd_solver='randomized'`. Additional number of random vectors to sample the range of `X` to ensure proper conditioning.                                                                                                                                                                                                                                                                                                                                                                   |
| `power_iteration_normalizer` | {'auto', 'QR', 'LU', 'none'}                                | `'auto'` | Power iteration normalizer for randomized SVD solver. Not used by ARPACK.                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `random_state`               | int, RandomState instance or None                           | `None`   | Used when the 'arpack' or 'randomized' solvers are used. Pass an int for reproducible results.                                                                                                                                                                                                                                                                                                                                                                                                               |

### `sklearn.preprocessing.StandardScaler`

标准化（不减维）：逐特征去均值、按单位方差缩放，常作为线性 / 贝叶斯类模型的前置步骤。

官方文档：[sklearn.preprocessing.StandardScaler](https://scikit-learn.org/1.5/modules/generated/sklearn.preprocessing.StandardScaler.html)


| Parameter   | Type | Default | Description                                                                                                   |
| ----------- | ---- | ------- | ------------------------------------------------------------------------------------------------------------- |
| `copy`      | bool | `True`  | If False, try to avoid a copy and do inplace scaling instead.                                                 |
| `with_mean` | bool | `True`  | If True, center the data before scaling. This does not work (and will raise an exception) on sparse matrices. |
| `with_std`  | bool | `True`  | If True, scale the data to unit variance (or equivalently, unit standard deviation).                          |

---

## 二、模型训练 — model_kwargs

### `sklearn.linear_model.LinearRegression`

普通最小二乘线性回归，无正则项。

官方文档：[sklearn.linear_model.LinearRegression](https://scikit-learn.org/1.5/modules/generated/sklearn.linear_model.LinearRegression.html)


| Parameter       | Type | Default | Description                                                                                                                                                                           |
| --------------- | ---- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `fit_intercept` | bool | `True`  | Whether to calculate the intercept for this model. If set to False, no intercept will be used in calculations (i.e. data is expected to be centered).                                 |
| `copy_X`        | bool | `True`  | If True, X will be copied; else, it may be overwritten.                                                                                                                               |
| `n_jobs`        | int  | `None`  | The number of jobs to use for the computation. Only provides speedup if`n_targets > 1` and X is sparse or `positive` is set to True. `None` means 1; `-1` means using all processors. |
| `positive`      | bool | `False` | When set to True, forces the coefficients to be positive. Only supported for dense arrays.                                                                                            |

### `sklearn.linear_model.BayesianRidge`

贝叶斯岭回归：自动估计正则强度，输出后验不确定性。

官方文档：[sklearn.linear_model.BayesianRidge](https://scikit-learn.org/1.5/modules/generated/sklearn.linear_model.BayesianRidge.html)


| Parameter       | Type  | Default | Description                                                                                                                                           |
| --------------- | ----- | ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `max_iter`      | int   | `300`   | Maximum number of iterations over the complete dataset before stopping.                                                                               |
| `tol`           | float | `1e-3`  | Stop the algorithm if w has converged.                                                                                                                |
| `alpha_1`       | float | `1e-6`  | Hyper-parameter: shape parameter for the Gamma distribution prior over the alpha parameter.                                                           |
| `alpha_2`       | float | `1e-6`  | Hyper-parameter: inverse scale parameter (rate parameter) for the Gamma distribution prior over the alpha parameter.                                  |
| `lambda_1`      | float | `1e-6`  | Hyper-parameter: shape parameter for the Gamma distribution prior over the lambda parameter.                                                          |
| `lambda_2`      | float | `1e-6`  | Hyper-parameter: inverse scale parameter (rate parameter) for the Gamma distribution prior over the lambda parameter.                                 |
| `alpha_init`    | float | `None`  | Initial value for alpha (precision of the noise). If not set,`alpha_init` is 1/Var(y).                                                                |
| `lambda_init`   | float | `None`  | Initial value for lambda (precision of the weights). If not set,`lambda_init` is 1.                                                                   |
| `compute_score` | bool  | `False` | If True, compute the log marginal likelihood at each iteration of the optimization.                                                                   |
| `fit_intercept` | bool  | `True`  | Whether to calculate the intercept for this model. If set to False, no intercept will be used in calculations (i.e. data is expected to be centered). |
| `copy_X`        | bool  | `True`  | If True, X will be copied; else, it may be overwritten.                                                                                               |
| `verbose`       | bool  | `False` | Verbose mode when fitting the model.                                                                                                                  |

### `sklearn.ensemble.RandomForestRegressor`

随机森林回归（Bagging 集成）。

官方文档：[sklearn.ensemble.RandomForestRegressor](https://scikit-learn.org/1.5/modules/generated/sklearn.ensemble.RandomForestRegressor.html)


| Parameter                  | Type                                                           | Default           | Description                                                                                                                                                                                                                                                                                                                 |
| -------------------------- | -------------------------------------------------------------- | ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `n_estimators`             | int                                                            | `100`             | The number of trees in the forest.                                                                                                                                                                                                                                                                                          |
| `criterion`                | {'squared_error', 'absolute_error', 'friedman_mse', 'poisson'} | `'squared_error'` | The function to measure the quality of a split: 'squared_error' for MSE (minimizes the L2 loss), 'friedman_mse' for MSE with Friedman's improvement score, 'absolute_error' for MAE (minimizes the L1 loss; significantly slower), 'poisson' uses reduction in Poisson deviance.                                            |
| `max_depth`                | int                                                            | `None`            | The maximum depth of the tree. If None, nodes are expanded until all leaves are pure or until all leaves contain less than`min_samples_split` samples.                                                                                                                                                                      |
| `min_samples_split`        | int or float                                                   | `2`               | The minimum number of samples required to split an internal node. If int, the minimum number; if float, a fraction and`ceil(min_samples_split * n_samples)` are the minimum.                                                                                                                                                |
| `min_samples_leaf`         | int or float                                                   | `1`               | The minimum number of samples required to be at a leaf node. If int, the minimum number; if float, a fraction and`ceil(min_samples_leaf * n_samples)` are the minimum for each node. May have the effect of smoothing the model.                                                                                            |
| `min_weight_fraction_leaf` | float                                                          | `0.0`             | The minimum weighted fraction of the sum total of weights required to be at a leaf node.                                                                                                                                                                                                                                    |
| `max_features`             | {'sqrt', 'log2', None}, int or float                           | `1.0`             | The number of features to consider when looking for the best split. If int, that many features; if float, a fraction; 'sqrt' → sqrt(n_features); 'log2' → log2(n_features); None or 1.0 → all features. The default of 1.0 is equivalent to bagged trees; more randomness can be achieved with smaller values, e.g. 0.3. |
| `max_leaf_nodes`           | int                                                            | `None`            | Grow trees with`max_leaf_nodes` in best-first fashion. If None, unlimited number of leaf nodes.                                                                                                                                                                                                                             |
| `min_impurity_decrease`    | float                                                          | `0.0`             | A node will be split if this split induces a decrease of the impurity greater than or equal to this value.                                                                                                                                                                                                                  |
| `bootstrap`                | bool                                                           | `True`            | Whether bootstrap samples are used when building trees. If False, the whole dataset is used to build each tree.                                                                                                                                                                                                             |
| `oob_score`                | bool or callable                                               | `False`           | Whether to use out-of-bag samples to estimate the generalization score. Only available if`bootstrap=True`.                                                                                                                                                                                                                  |
| `n_jobs`                   | int                                                            | `None`            | The number of jobs to run in parallel, parallelized over the trees.`None` means 1; `-1` means using all processors.                                                                                                                                                                                                         |
| `random_state`             | int, RandomState instance or None                              | `None`            | Controls the randomness of the bootstrapping of samples and of the feature sampling at each node. Pass an int for reproducible results.                                                                                                                                                                                     |
| `verbose`                  | int                                                            | `0`               | Controls the verbosity when fitting and predicting.                                                                                                                                                                                                                                                                         |
| `warm_start`               | bool                                                           | `False`           | When True, reuse the solution of the previous call to fit and add more estimators to the ensemble.                                                                                                                                                                                                                          |
| `ccp_alpha`                | non-negative float                                             | `0.0`             | Complexity parameter used for Minimal Cost-Complexity Pruning. By default, no pruning is performed.                                                                                                                                                                                                                         |
| `max_samples`              | int or float                                                   | `None`            | If`bootstrap` is True, the number of samples to draw from X to train each base estimator. If None, draw `X.shape[0]`; if int, draw `max_samples`; if float in `(0.0, 1.0]`, draw `max(round(n_samples * max_samples), 1)`.                                                                                                  |
| `monotonic_cst`            | array-like of int of shape (n_features)                        | `None`            | Monotonicity constraint to enforce on each feature: 1 = monotonically increasing, 0 = no constraint, -1 = monotonically decreasing. Not supported for multioutput regressions or data with missing values.                                                                                                                  |

### `sklearn.linear_model.LogisticRegression`

逻辑回归（线性分类器）。`C` 为正则强度的倒数，越小正则越强。

官方文档：[sklearn.linear_model.LogisticRegression](https://scikit-learn.org/1.5/modules/generated/sklearn.linear_model.LogisticRegression.html)


| Parameter           | Type                                                                  | Default   | Description                                                                                                   |
| ------------------- | --------------------------------------------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------- |
| `penalty`           | {'l1', 'l2', 'elasticnet', None}                                      | `'l2'`    | Norm used in the penalization.                                                                                |
| `dual`              | bool                                                                  | `False`   | Dual or primal formulation; only supported by the`liblinear` solver.                                          |
| `tol`               | float                                                                 | `1e-4`    | Tolerance for stopping criteria.                                                                              |
| `C`                 | float                                                                 | `1.0`     | Inverse of regularization strength; must be a positive float. Smaller values specify stronger regularization. |
| `fit_intercept`     | bool                                                                  | `True`    | Whether to calculate the intercept for this model.                                                            |
| `intercept_scaling` | float                                                                 | `1.0`     | Useful only when the solver is`liblinear` and `fit_intercept=True`.                                           |
| `class_weight`      | dict or 'balanced'                                                    | `None`    | Weights associated with classes; 'balanced' adjusts weights inversely proportional to class frequencies.      |
| `random_state`      | int, RandomState instance or None                                     | `None`    | Used when`solver` is `sag`, `saga` or `liblinear` to shuffle the data.                                        |
| `solver`            | {'lbfgs', 'liblinear', 'newton-cg', 'newton-cholesky', 'sag', 'saga'} | `'lbfgs'` | Algorithm used in the optimization problem.                                                                   |
| `max_iter`          | int                                                                   | `100`     | Maximum number of iterations for the solvers to converge.                                                     |
| `multi_class`       | {'auto', 'ovr', 'multinomial'}                                        | `'auto'`  | Multiclass strategy (deprecated in sklearn 1.5, use default).                                                 |
| `verbose`           | int                                                                   | `0`       | Verbosity for the`liblinear` and `lbfgs` solvers.                                                             |
| `warm_start`        | bool                                                                  | `False`   | When True, reuse the solution of the previous call to fit as initialization.                                  |
| `n_jobs`            | int                                                                   | `None`    | Number of CPU cores used when`multi_class='ovr'`; `None` means 1, `-1` means all processors.                  |
| `l1_ratio`          | float                                                                 | `None`    | Elastic-Net mixing parameter, with`0 <= l1_ratio <= 1`; only used with `penalty='elasticnet'`.                |

### `sklearn.ensemble.RandomForestClassifier`

随机森林分类（Bagging 树集成）。参数与回归版基本一致。

官方文档：[sklearn.ensemble.RandomForestClassifier](https://scikit-learn.org/1.5/modules/generated/sklearn.ensemble.RandomForestClassifier.html)


| Parameter                  | Type                                 | Default  | Description                                                                                                |
| -------------------------- | ------------------------------------ | -------- | ---------------------------------------------------------------------------------------------------------- |
| `n_estimators`             | int                                  | `100`    | The number of trees in the forest.                                                                         |
| `criterion`                | {'gini', 'entropy', 'log_loss'}      | `'gini'` | The function to measure the quality of a split.                                                            |
| `max_depth`                | int                                  | `None`   | The maximum depth of the tree.                                                                             |
| `min_samples_split`        | int or float                         | `2`      | The minimum number of samples required to split an internal node.                                          |
| `min_samples_leaf`         | int or float                         | `1`      | The minimum number of samples required to be at a leaf node.                                               |
| `min_weight_fraction_leaf` | float                                | `0.0`    | The minimum weighted fraction of the sum total of weights required to be at a leaf node.                   |
| `max_features`             | {'sqrt', 'log2', None}, int or float | `'sqrt'` | The number of features to consider when looking for the best split.                                        |
| `max_leaf_nodes`           | int                                  | `None`   | Grow trees with`max_leaf_nodes` in best-first fashion.                                                     |
| `min_impurity_decrease`    | float                                | `0.0`    | A node will be split if this split induces a decrease of the impurity greater than or equal to this value. |
| `bootstrap`                | bool                                 | `True`   | Whether bootstrap samples are used when building trees.                                                    |
| `oob_score`                | bool or callable                     | `False`  | Whether to use out-of-bag samples to estimate the generalization score.                                    |
| `n_jobs`                   | int                                  | `None`   | The number of jobs to run in parallel, parallelized over the trees.                                        |
| `random_state`             | int, RandomState instance or None    | `None`   | Controls the randomness of the bootstrapping of samples and of the feature sampling at each node.          |
| `verbose`                  | int                                  | `0`      | Controls the verbosity when fitting and predicting.                                                        |
| `warm_start`               | bool                                 | `False`  | When True, reuse the solution of the previous call to fit and add more estimators to the ensemble.         |
| `class_weight`             | dict, list of dict or 'balanced'     | `None`   | Weights associated with classes; 'balanced' adjusts weights inversely proportional to class frequencies.   |
| `ccp_alpha`                | non-negative float                   | `0.0`    | Complexity parameter used for Minimal Cost-Complexity Pruning.                                             |
| `max_samples`              | int or float                         | `None`   | If`bootstrap` is True, the number of samples to draw from X to train each base estimator.                  |

### `sklearn.svm.SVC`

支持向量分类。默认 RBF 核；`C` 起正则作用，`gamma` 控制核宽度。注意 `probability=False` 时只能 `predict` 标签，不能 `predict_proba`（本框架输出标签，无需开启）。

官方文档：[sklearn.svm.SVC](https://scikit-learn.org/1.5/modules/generated/sklearn.svm.SVC.html)


| Parameter                 | Type                                                            | Default   | Description                                                                                                                   |
| ------------------------- | --------------------------------------------------------------- | --------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `C`                       | float                                                           | `1.0`     | Regularization parameter; the strength of the regularization is inversely proportional to C.                                  |
| `kernel`                  | {'linear', 'poly', 'rbf', 'sigmoid', 'precomputed'} or callable | `'rbf'`   | Specifies the kernel type to be used in the algorithm.                                                                        |
| `degree`                  | int                                                             | `3`       | Degree of the polynomial kernel function ('poly'); ignored by all other kernels.                                              |
| `gamma`                   | {'scale', 'auto'} or float                                      | `'scale'` | Kernel coefficient for 'rbf', 'poly' and 'sigmoid'.                                                                           |
| `coef0`                   | float                                                           | `0.0`     | Independent term in kernel function; only significant in 'poly' and 'sigmoid'.                                                |
| `shrinking`               | bool                                                            | `True`    | Whether to use the shrinking heuristic.                                                                                       |
| `probability`             | bool                                                            | `False`   | Whether to enable probability estimates; enabling is inconsistent with`predict` and slows training.                           |
| `tol`                     | float                                                           | `1e-3`    | Tolerance for stopping criterion.                                                                                             |
| `cache_size`              | float                                                           | `200`     | Specify the size of the kernel cache (in MB).                                                                                 |
| `class_weight`            | dict or 'balanced'                                              | `None`    | Set the parameter C of class i to`class_weight[i]*C`; 'balanced' adjusts weights inversely proportional to class frequencies. |
| `verbose`                 | bool                                                            | `False`   | Enable verbose output.                                                                                                        |
| `max_iter`                | int                                                             | `-1`      | Hard limit on iterations within solver, or -1 for no limit.                                                                   |
| `decision_function_shape` | {'ovo', 'ovr'}                                                  | `'ovr'`   | Whether to return a one-vs-rest decision function of shape (n_samples, n_classes) as all other classifiers.                   |
| `break_ties`              | bool                                                            | `False`   | If true,`decision_function_shape='ovr'` and `n_classes > 2`, `predict` breaks ties according to the confidence values.        |
| `random_state`            | int, RandomState instance or None                               | `None`    | Controls the pseudo random number generation for shuffling the data for probability estimates.                                |

## 算法调用示例

在本包目录：

```text
python -m cli
```

```python
from calibrate.sklearn_code.cli.sklearn_code_cli import process

process()
```

未写的路径先读 `resource/conf.ini`。`process` 按需训练 `SklearnCal`，再预测并写出结果。
