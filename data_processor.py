"""
Агрегирующий класс. После внедрения паттерна «Стратегия»:
- больше не содержит логики проверки аномалий;
- хранит словарь стратегий по типу сенсора (dict);
- делегирует проверку объекту-стратегии.
"""
from dataclasses import dataclass
from queue import Queue, Empty
from typing import Dict, List, Optional

from sensors import Measurement
from anomaly_strategies import AnomalyStrategy, AnomalyResult


@dataclass
class ProcessingResult:
    """Результат обработки одного измерения."""
    measurement: Measurement
    status: str          # "OK" | "WARNING" | "UNKNOWN_SENSOR"
    message: str
    strategy_name: str = ""


class DataProcessor:
    """Агрегирующий класс — контекст паттерна «Стратегия»."""

    def __init__(self) -> None:
        self._stream: Queue[Measurement] = Queue()          # FIFO-поток
        self._strategies: Dict[str, AnomalyStrategy] = {}   # тип сенсора -> стратегия
        self._history: List[ProcessingResult] = []
        self._measurement_history: List[Measurement] = []   # контекст для Spike

    # управление стратегиями (dict) 
    def set_strategy(self, sensor_type: str, strategy: AnomalyStrategy) -> None:
        """Назначить стратегию для типа сенсора (заменяет существующую)."""
        self._strategies[sensor_type] = strategy

    def remove_strategy(self, sensor_type: str) -> bool:
        """Удалить стратегию. Возвращает True, если запись была."""
        return self._strategies.pop(sensor_type, None) is not None

    def find_strategy(self, sensor_type: str) -> Optional[AnomalyStrategy]:
        """Быстрый поиск стратегии по ключу (O(1))."""
        return self._strategies.get(sensor_type)

    # управление потоком (queue) 

    def push_measurement(self, measurement: Measurement) -> None:
        self._stream.put(measurement)

    def push_many(self, measurements: List[Measurement]) -> None:
        for m in measurements:
            self.push_measurement(m)

    # обработка 

    def process_stream(self) -> List[ProcessingResult]:
        session_results: List[ProcessingResult] = []

        while True:
            try:
                measurement = self._stream.get_nowait()
            except Empty:
                break

            strategy = self._strategies.get(measurement.sensor_type)

            if strategy is None:
                result = ProcessingResult(
                    measurement=measurement,
                    status="UNKNOWN_SENSOR",
                    message=f"нет стратегии для '{measurement.sensor_type}'",
                    strategy_name="—",
                )
            else:
                anomaly: AnomalyResult = strategy.check(
                    measurement, self._measurement_history
                )
                result = ProcessingResult(
                    measurement=measurement,
                    status="WARNING" if anomaly.is_anomaly else "OK",
                    message=anomaly.reason,
                    strategy_name=strategy.name(),
                )

            session_results.append(result)
            self._history.append(result)
            self._measurement_history.append(measurement)
            self._stream.task_done()

        return session_results

    # доступ к данным 
    @property
    def pending_count(self) -> int:
        return self._stream.qsize()

    @property
    def history(self) -> List[ProcessingResult]:
        return list(self._history)

    def stats(self) -> Dict[str, int]:
        summary = {"OK": 0, "WARNING": 0, "UNKNOWN_SENSOR": 0}
        for r in self._history:
            summary[r.status] += 1
        return summary
