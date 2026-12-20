"""
Паттерн «Стратегия»: алгоритмы детектирования аномалий.

Контекст (DataProcessor) не знает, каким способом проверяется измерение —
он лишь вызывает интерфейс AnomalyStrategy.check().

Добавление новой стратегии не требует изменения DataProcessor (OCP).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from sensors import Measurement


@dataclass(frozen=True)
class AnomalyResult:
    """Результат проверки одного измерения стратегией."""
    is_anomaly: bool
    reason: str


class AnomalyStrategy(ABC):
    """Интерфейс стратегии детектирования аномалий."""

    @abstractmethod
    def check(self, measurement: Measurement,
              history: list[Measurement]) -> AnomalyResult:
        """
        Проверить измерение на аномалию.

        :param measurement: текущее измерение
        :param history: предыдущие измерения (по порядку)
        :return: AnomalyResult с флагом и объяснением
        """
        raise NotImplementedError

    @abstractmethod
    def name(self) -> str:
        """Человекочитаемое имя стратегии (для логов/отчётов)."""
        raise NotImplementedError


# Стратегия 1: проверка по порогу

class ThresholdStrategy(AnomalyStrategy):
    """Аномалия, если значение выходит за пределы [min_value, max_value]."""

    def __init__(self, min_value: float, max_value: float) -> None:
        if min_value >= max_value:
            raise ValueError("min_value должен быть меньше max_value")
        self._min_value = min_value
        self._max_value = max_value

    @property
    def min_value(self) -> float:
        return self._min_value

    @property
    def max_value(self) -> float:
        return self._max_value

    def name(self) -> str:
        return f"Threshold[{self._min_value}, {self._max_value}]"

    def check(self, measurement: Measurement,
              history: list[Measurement]) -> AnomalyResult:
        v = measurement.value
        if v < self._min_value:
            return AnomalyResult(True, f"ниже минимума ({v} < {self._min_value})")
        if v > self._max_value:
            return AnomalyResult(True, f"выше максимума ({v} > {self._max_value})")
        return AnomalyResult(False, "в пределах нормы")


# Стратегия 2: проверка на резкий скачок

class SpikeStrategy(AnomalyStrategy):
    """
    Аномалия, если значение резко изменилось относительно предыдущего
    измерения того же сенсора: |current - previous| > max_delta.
    Если предыдущего измерения нет — аномалии нет (не с чем сравнивать).
    """

    def __init__(self, max_delta: float) -> None:
        if max_delta <= 0:
            raise ValueError("max_delta должен быть положительным")
        self._max_delta = max_delta

    @property
    def max_delta(self) -> float:
        return self._max_delta

    def name(self) -> str:
        return f"Spike[max_delta={self._max_delta}]"

    def check(self, measurement: Measurement,
              history: list[Measurement]) -> AnomalyResult:
        previous: Optional[Measurement] = None
        for h in reversed(history):
            if h.sensor_type == measurement.sensor_type:
                previous = h
                break

        if previous is None:
            return AnomalyResult(False, "нет предыдущего измерения для сравнения")

        delta = abs(measurement.value - previous.value)
        if delta > self._max_delta:
            return AnomalyResult(
                True,
                f"резкий скачок: |{measurement.value} - {previous.value}| = "
                f"{delta:.3f} > {self._max_delta}",
            )
        return AnomalyResult(False, f"изменение {delta:.3f} в пределах нормы")


# Композитная стратегия (дополнительно): ИЛИ по нескольким стратегиям

class CompositeStrategy(AnomalyStrategy):
    """
    Аномалия, если хотя бы одна из вложенных стратегий зафиксировала аномалию.
    Демонстрирует расширяемость паттерна без изменения DataProcessor.
    """

    def __init__(self, strategies: list[AnomalyStrategy]) -> None:
        if not strategies:
            raise ValueError("Нужна хотя бы одна стратегия")
        self._strategies = strategies

    def name(self) -> str:
        return "Composite[" + " + ".join(s.name() for s in self._strategies) + "]"

    def check(self, measurement: Measurement,
              history: list[Measurement]) -> AnomalyResult:
        reasons: list[str] = []
        for s in self._strategies:
            r = s.check(measurement, history)
            if r.is_anomaly:
                reasons.append(f"{s.name()}: {r.reason}")
        if reasons:
            return AnomalyResult(True, "; ".join(reasons))
        return AnomalyResult(False, "все стратегии: норма")
