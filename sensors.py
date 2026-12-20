from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
import csv
import json


@dataclass(frozen=True)
class Measurement:
    """Одно показание датчика. frozen=True — объект неизменяем."""
    sensor_type: str
    value: float
    timestamp: datetime

    def __str__(self) -> str:
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.sensor_type}: {self.value}"


class DataSource(ABC):
    """Абстрактный источник данных."""

    def __init__(self, source_path: str) -> None:
        if not source_path:
            raise ValueError("Путь к источнику не может быть пустым")
        self._source_path = source_path  # инкапсуляция: защищённый атрибут

    @property
    def source_path(self) -> str:
        """Только чтение: снаружи путь изменить нельзя."""
        return self._source_path

    @abstractmethod
    def read_data(self) -> list[Measurement]:
        """Каждый наследник обязан реализовать чтение своих данных."""
        raise NotImplementedError


class CsvDataSource(DataSource):
    """Чтение показаний из CSV: колонки sensor_type,value,timestamp."""

    def read_data(self) -> list[Measurement]:
        result: list[Measurement] = []
        with open(self._source_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                result.append(Measurement(
                    sensor_type=row["sensor_type"],
                    value=float(row["value"]),
                    timestamp=datetime.fromisoformat(row["timestamp"]),
                ))
        return result


class JsonDataSource(DataSource):
    """Чтение показаний из JSON-массива объектов."""

    def read_data(self) -> list[Measurement]:
        with open(self._source_path, encoding="utf-8") as f:
            records = json.load(f)
        return [
            Measurement(
                sensor_type=rec["sensor_type"],
                value=float(rec["value"]),
                timestamp=datetime.fromisoformat(rec["timestamp"]),
            )
            for rec in records
        ]
