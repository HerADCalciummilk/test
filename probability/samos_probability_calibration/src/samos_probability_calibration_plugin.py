# -*- coding: utf-8 -*-
"""SAMOS 概率订正插件。训练和订正函数在 ``samos_calibration.py``。"""
from __future__ import annotations

from typing import Any, Optional, Sequence

from ancillary.utils.base_plugin import BasePlugin

from probability.emos_probability_calibration.src.emos_calibration import (
    create_prob_template,
)
from probability.samos_probability_calibration.src.samos_calibration import (
    apply_samos,
    train_samos,
)


class SamosProbabilityCalibrationPlugin(BasePlugin):
    """SAMOS 订正插件。

    SAMOS（Standardized Anomaly Model Output Statistics，标准化异常模式输出统计）
    先用 GAM（Generalized Additive Model，广义可加模型）估计气候均值和标准差，
    把变量换成标准化异常，再做 EMOS（Ensemble Model Output Statistics，集合模式输出统计），
    最后用实况气候态还原。

    - ``task=train`` → ``train_samos``
    - ``task=apply`` → ``apply_samos``（可经 ``thresholds`` 内部调用 ``create_prob_template``）
    - ``task=create_prob_template`` → ``create_prob_template``（与 EMOS / CLI 共用）
    """

    def process(
        self,
        task: str = "apply",
        *,
        # —— 训练 / 订正共用 ——
        historic_forecasts: Any = None,
        truths: Any = None,
        forecast_gams: Any = None,
        truth_gams: Any = None,
        gam_features: Optional[Sequence[str]] = None,
        gam_additional_fields: Optional[Sequence[Any]] = None,
        emos_additional_fields: Optional[Sequence[Any]] = None,
        var_name: Optional[str] = None,
        levels: Optional[Sequence[float]] = None,
        distribution: str = "norm",
        # 异常空间 EMOS 训练（经 train_samos → train_emos）
        emos_kwargs: Optional[dict] = None,
        point_by_point: bool = False,
        use_default_initial_guess: bool = False,
        predictor: str = "mean",
        tolerance: float = 0.02,
        max_iterations: int = 1000,
        proportion_of_nans: float = 0.5,
        # —— 订正 / 概率模板 ——
        forecast: Any = None,
        emos_coefficients: Any = None,
        prob_template: Any = None,
        thresholds: Optional[Sequence[float]] = None,
        thresholds_operator: str = "below",
        diagnostic_name: Optional[str] = None,
        realizations_count: Optional[int] = None,
        ignore_ecc_bounds: bool = True,
        tolerate_time_mismatch: bool = False,
        randomise: bool = False,
        random_seed: Optional[int] = None,
        percentiles: Optional[Sequence] = None,
    ):
        """按任务训练系数、构造概率模板或订正预报。

        参数
        ----
        task :
            ``train`` / ``apply`` / ``create_prob_template``。
        historic_forecasts, truths :
            训练用历史预报与实况。
        forecast_gams, truth_gams, gam_features, gam_additional_fields :
            已拟合 GAM 与特征（须与 ``train_gams`` 一致）。
        emos_additional_fields :
            异常空间 EMOS 附加场；默认 ``None``（推荐）。
        forecast, emos_coefficients :
            订正用当前预报与 ``train_samos`` 得到的系数。
        thresholds, thresholds_operator, diagnostic_name :
            概率模板参数。``task=apply`` 且未给 ``prob_template`` 时，
            若提供 ``thresholds`` 则内部调用 ``create_prob_template``（与 CLI 一致）。
        prob_template :
            已有概率模板；优先于由 ``thresholds`` 新建。
        percentiles, realizations_count 等 :
            分位 / 集合输出相关参数。
        """
        name = (task or "apply").strip().lower()
        if name == "train":
            if (
                historic_forecasts is None
                or truths is None
                or forecast_gams is None
                or truth_gams is None
                or gam_features is None
            ):
                raise ValueError(
                    "task=train 需要 historic_forecasts、truths、"
                    "forecast_gams、truth_gams、gam_features"
                )
            trainer = dict(emos_kwargs or {})
            trainer.setdefault("point_by_point", point_by_point)
            trainer.setdefault("use_default_initial_guess", use_default_initial_guess)
            trainer.setdefault("predictor", predictor)
            trainer.setdefault("tolerance", tolerance)
            trainer.setdefault("max_iterations", max_iterations)
            trainer.setdefault("proportion_of_nans", proportion_of_nans)
            return train_samos(
                historic_forecasts,
                truths,
                forecast_gams,
                truth_gams,
                gam_features,
                gam_additional_fields=gam_additional_fields,
                emos_additional_fields=emos_additional_fields,
                distribution=distribution,
                emos_kwargs=trainer,
                var_name=var_name,
                levels=levels,
            )
        if name == "create_prob_template":
            if forecast is None or thresholds is None:
                raise ValueError(
                    "task=create_prob_template 需要 forecast 与 thresholds"
                )
            return create_prob_template(
                forecast,
                thresholds,
                thresholds_operator,
                diagnostic_name=diagnostic_name,
                var_name=var_name,
            )
        if name == "apply":
            if (
                forecast is None
                or forecast_gams is None
                or truth_gams is None
                or emos_coefficients is None
                or gam_features is None
            ):
                raise ValueError(
                    "task=apply 需要 forecast、forecast_gams、truth_gams、"
                    "emos_coefficients、gam_features"
                )
            template = prob_template
            if template is None and thresholds is not None:
                template = create_prob_template(
                    forecast,
                    thresholds,
                    thresholds_operator,
                    diagnostic_name=diagnostic_name,
                    var_name=var_name,
                )
            return apply_samos(
                forecast,
                forecast_gams,
                truth_gams,
                emos_coefficients,
                gam_features,
                gam_additional_fields=gam_additional_fields,
                emos_additional_fields=emos_additional_fields,
                prob_template=template,
                var_name=var_name,
                levels=levels,
                realizations_count=realizations_count,
                ignore_ecc_bounds=ignore_ecc_bounds,
                tolerate_time_mismatch=tolerate_time_mismatch,
                predictor=predictor,
                randomise=randomise,
                random_seed=random_seed,
                percentiles=percentiles,
            )
        raise ValueError("task 只能是 train、apply 或 create_prob_template")


__all__ = [
    "SamosProbabilityCalibrationPlugin",
    "apply_samos",
    "train_samos",
    "create_prob_template",
]
