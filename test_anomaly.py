"""
Модульные тесты для паттерна «Стратегия» и его интеграции в DataProcessor.
Запуск: python -m unittest test_anomaly -v
"""
import unittest
from datetime import datetime

from sensors import Measurement
from anomaly_strategies import (
    ThresholdStrategy,
    SpikeStrategy,
    CompositeStrategy,
)
from data_processor import DataProcessor


def m(sensor_type: str, value: float, minute: int = 0) -> Measurement:
    return Measurement(
        sensor_type=sensor_type,
        value=value,
        timestamp=datetime(2026, 12, 9, 10, minute, 0),
    )


class TestThresholdStrategy(unittest.TestCase):
    def setUp(self):
        self.s = ThresholdStrategy(10.0, 20.0)

    def test_ok_within_bounds(self):
        self.assertFalse(self.s.check(m("t", 15.0), []).is_anomaly)

    def test_ok_at_boundaries(self):
        self.assertFalse(self.s.check(m("t", 10.0), []).is_anomaly)
        self.assertFalse(self.s.check(m("t", 20.0), []).is_anomaly)

    def test_anomaly_below_min(self):
        r = self.s.check(m("t", 9.99), [])
        self.assertTrue(r.is_anomaly)
        self.assertIn("ниже минимума", r.reason)

    def test_anomaly_above_max(self):
        r = self.s.check(m("t", 20.01), [])
        self.assertTrue(r.is_anomaly)
        self.assertIn("выше максимума", r.reason)

    def test_invalid_bounds_raise(self):
        with self.assertRaises(ValueError):
            ThresholdStrategy(20.0, 10.0)
        with self.assertRaises(ValueError):
            ThresholdStrategy(10.0, 10.0)

    def test_name(self):
        self.assertEqual(self.s.name(), "Threshold[10.0, 20.0]")


class TestSpikeStrategy(unittest.TestCase):
    def setUp(self):
        self.s = SpikeStrategy(max_delta=5.0)

    def test_no_previous_no_anomaly(self):
        r = self.s.check(m("t", 100.0), [])
        self.assertFalse(r.is_anomaly)
        self.assertIn("нет предыдущего", r.reason)

    def test_no_anomaly_within_delta(self):
        r = self.s.check(m("t", 14.0), [m("t", 10.0)])
        self.assertFalse(r.is_anomaly)

    def test_anomaly_on_spike_up(self):
        r = self.s.check(m("t", 16.0), [m("t", 10.0)])
        self.assertTrue(r.is_anomaly)
        self.assertIn("резкий скачок", r.reason)

    def test_anomaly_on_spike_down(self):
        r = self.s.check(m("t", 4.0), [m("t", 10.0)])
        self.assertTrue(r.is_anomaly)

    def test_only_same_sensor_compared(self):
        # в истории только humidity — для temperature предыдущего нет
        r = self.s.check(m("temperature", 999.0), [m("humidity", 50.0)])
        self.assertFalse(r.is_anomaly)

    def test_invalid_delta_raise(self):
        with self.assertRaises(ValueError):
            SpikeStrategy(0.0)
        with self.assertRaises(ValueError):
            SpikeStrategy(-1.0)


class TestCompositeStrategy(unittest.TestCase):
    def setUp(self):
        self.s = CompositeStrategy([
            ThresholdStrategy(10.0, 20.0),
            SpikeStrategy(max_delta=3.0),
        ])

    def test_no_anomaly(self):
        r = self.s.check(m("t", 15.0), [m("t", 14.0)])
        self.assertFalse(r.is_anomaly)

    def test_anomaly_by_threshold(self):
        r = self.s.check(m("t", 25.0), [m("t", 24.0)])
        self.assertTrue(r.is_anomaly)
        self.assertIn("Threshold", r.reason)

    def test_anomaly_by_spike(self):
        r = self.s.check(m("t", 19.0), [m("t", 10.0)])
        self.assertTrue(r.is_anomaly)
        self.assertIn("Spike", r.reason)

    def test_empty_strategies_raise(self):
        with self.assertRaises(ValueError):
            CompositeStrategy([])


class TestDataProcessor(unittest.TestCase):
    def setUp(self):
        self.p = DataProcessor()
        self.p.set_strategy("temperature", ThresholdStrategy(10.0, 20.0))

    def test_unknown_sensor(self):
        self.p.push_measurement(m("pressure", 1000.0))
        res = self.p.process_stream()
        self.assertEqual(res[0].status, "UNKNOWN_SENSOR")

    def test_ok_and_warning(self):
        self.p.push_many([m("temperature", 15.0), m("temperature", 25.0)])
        res = self.p.process_stream()
        self.assertEqual(res[0].status, "OK")
        self.assertEqual(res[1].status, "WARNING")

    def test_strategy_swapping(self):
        # меняем стратегию на Spike во время работы
        self.p.set_strategy("temperature", SpikeStrategy(max_delta=5.0))
        self.p.push_many([m("temperature", 15.0), m("temperature", 25.0)])
        res = self.p.process_stream()
        self.assertEqual(res[0].status, "OK")       # нет предыдущего
        self.assertEqual(res[1].status, "WARNING")  # скачок 10 > 5

    def test_find_and_remove_strategy(self):
        self.assertIsNotNone(self.p.find_strategy("temperature"))
        self.assertTrue(self.p.remove_strategy("temperature"))
        self.assertIsNone(self.p.find_strategy("temperature"))
        self.assertFalse(self.p.remove_strategy("temperature"))

    def test_stats(self):
        self.p.push_many([
            m("temperature", 15.0),
            m("temperature", 25.0),
            m("pressure", 1000.0),
        ])
        self.p.process_stream()
        self.assertEqual(
            self.p.stats(),
            {"OK": 1, "WARNING": 1, "UNKNOWN_SENSOR": 1},
        )

    def test_history_preserved(self):
        self.p.push_many([m("temperature", 15.0), m("temperature", 25.0)])
        self.p.process_stream()
        self.assertEqual(len(self.p.history), 2)


if __name__ == "__main__":
    unittest.main()
