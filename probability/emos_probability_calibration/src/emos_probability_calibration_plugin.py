# -*- coding: utf-8 -*-
"""EMOS 概率订正插件入口。系数估计与订正见 ``emos_calibration`` / ``emos_core``。"""
from __future__ import annotations

from typing import Any, Optional, Sequence

from ancillary.utils.base_plugin import BasePlugin

from .emos_calibration import apply_emos, create_prob_template, train_emos
from .emos_core import (
    ApplyEMOS,
    CalibratedForecastDistributionParameters,
    EstimateCoefficientsForEnsembleCalibration,
)


class EmosProbabilityCalibrationPlugin(BasePlugin):
    """EMOS 订正插件。

    EMOS（Ensemble Model Output Statistics，集合模式输出统计）
    用 CRPS（Continuous Ranked Probability Score，连续等级概率评分）
    最小化估计位置和尺度系数，再生成集合、概率或分位数。

    - ``task=train`` → ``train_emos``
    - ``task=apply`` → ``apply_emos``（可经 ``thresholds`` 内部调用 ``create_prob_template``）
    - ``task=create_prob_template`` → ``create_prob_template``
    """

    def process(
        self,
        task: str = "apply",
        *,
        # —— train ——
        historic_forecasts: Any = None,
        truths: Any = None,
        additional_fields: Any = None,
        var_name: Optional[str] = None,
        value_col: Optional[str] = None,
        levels: Optional[Sequence[float]] = None,
        strict_training: bool = False,
        distribution: str = "norm",
        point_by_point: bool = False,
        use_default_initial_guess: bool = False,
        predictor: str = "mean",
        tolerance: float = 0.02,
        max_iterations: int = 1000,
        proportion_of_nans: float = 0.5,
        # —— apply / prob template ——
        forecast: Any = None,
        coefficients: Any = None,
        prob_template: Any = None,
        thresholds: Optional[Sequence[float]] = None,
        thresholds_operator: str = "below",
        diagnostic_name: Optional[str] = None,
        realizations_count: Optional[int] = None,
        ignore_ecc_bounds: bool = True,
        tolerate_time_mismatch: bool = False,
        randomise: bool = False,
        random_seed: Optional[int] = None,
        return_parameters: bool = False,
        percentiles: Optional[Sequence] = None,
    ):
        """按任务训练系数、构造概率模板或订正预报。

        参数
        ----
        task :
            ``train`` / ``apply`` / ``create_prob_template``。
        historic_forecasts, truths :
            训练用历史集合预报与实况。
        forecast, coefficients :
            订正用当前预报与已训练系数。
        thresholds, thresholds_operator, diagnostic_name :
            概率模板参数。``task=apply`` 且未给 ``prob_template`` 时，
            若提供 ``thresholds`` 则内部调用 ``create_prob_template``。
        prob_template :
            已有概率模板；优先于由 ``thresholds`` 新建。
        percentiles, realizations_count 等 :
            分位 / 集合输出相关参数。
        """
        name = (task or "apply").strip().lower()
        if name == "train":
            if historic_forecasts is None or truths is None:
                raise ValueError("task=train 需要 historic_forecasts 与 truths")
            return train_emos(
                historic_forecasts,
                truths,
                additional_fields=additional_fields,
                var_name=var_name,
                value_col=value_col,
                levels=levels,
                strict_training=strict_training,
                distribution=distribution,
                point_by_point=point_by_point,
                use_default_initial_guess=use_default_initial_guess,
                predictor=predictor,
                tolerance=tolerance,
                max_iterations=max_iterations,
                proportion_of_nans=proportion_of_nans,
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
                value_col=value_col,
            )
        if name == "apply":
            if forecast is None or coefficients is None:
                raise ValueError("task=apply 需要 forecast 与 coefficients")
            template = prob_template
            if template is None and thresholds is not None:
                template = create_prob_template(
                    forecast,
                    thresholds,
                    thresholds_operator,
                    diagnostic_name=diagnostic_name,
                    var_name=var_name,
                    value_col=value_col,
                )
            return apply_emos(
                forecast,
                coefficients,
                additional_fields=additional_fields,
                var_name=var_name,
                value_col=value_col,
                levels=levels,
                prob_template=template,
                realizations_count=realizations_count,
                ignore_ecc_bounds=ignore_ecc_bounds,
                tolerate_time_mismatch=tolerate_time_mismatch,
                predictor=predictor,
                randomise=randomise,
                random_seed=random_seed,
                return_parameters=return_parameters,
                percentiles=percentiles,
            )
        raise ValueError("task 只能是 train、apply 或 create_prob_template")


__all__ = [
    "ApplyEMOS",
    "CalibratedForecastDistributionParameters",
    "EmosProbabilityCalibrationPlugin",
    "EstimateCoefficientsForEnsembleCalibration",
    "create_prob_template",
]
