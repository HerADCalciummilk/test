# -*- coding: utf-8 -*-
"""确认 EMOS 包名插件为带 process 的正式入口。"""
import inspect
import unittest

from probability.emos_probability_calibration.src.emos_probability_calibration_plugin import (
    EmosProbabilityCalibrationPlugin,
)


class PluginEntryTest(unittest.TestCase):
    def test_plugin_exposes_named_process(self):
        plugin = EmosProbabilityCalibrationPlugin()
        self.assertTrue(callable(plugin.process))
        params = inspect.signature(plugin.process).parameters
        self.assertIn("task", params)
        self.assertIn("historic_forecasts", params)
        self.assertIn("truths", params)
        self.assertIn("forecast", params)
        self.assertIn("coefficients", params)
        self.assertIn("thresholds", params)
        self.assertIn("thresholds_operator", params)
        self.assertNotIn("kwargs", params)
        doc = (EmosProbabilityCalibrationPlugin.__doc__ or "") + (
            plugin.process.__doc__ or ""
        )
        self.assertIn("连续等级概率评分", doc)


if __name__ == "__main__":
    unittest.main()
