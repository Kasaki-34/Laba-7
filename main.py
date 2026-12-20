import json
from sensors import CsvDataSource, JsonDataSource
from data_processor import DataProcessor
from anomaly_strategies import (
    ThresholdStrategy,
    SpikeStrategy,
    CompositeStrategy,
)

#  тестовые файлы 
with open("data.csv", "w", encoding="utf-8") as f:
    f.write("sensor_type,value,timestamp\n")
    f.write("temperature,23.5,2026-12-09T10:00:00\n")
    f.write("humidity,58.1,2026-12-09T10:05:00\n")
    f.write("temperature,31.2,2026-12-09T10:10:00\n")
    f.write("temperature,60.0,2026-12-09T10:15:00\n")   # резкий скачок

with open("data.json", "w", encoding="utf-8") as f:
    json.dump([
        {"sensor_type": "pressure", "value": 1013.2, "timestamp": "2026-12-09T10:00:00"},
        {"sensor_type": "temperature", "value": 22.8, "timestamp": "2026-12-09T10:05:00"},
        {"sensor_type": "pressure", "value": 950.0, "timestamp": "2026-12-09T10:15:00"},
    ], f, ensure_ascii=False)

# конфигурация стратегий (паттерн Стратегия)
processor = DataProcessor()

# temperature: порог + скачок (композитная стратегия)
processor.set_strategy(
    "temperature",
    CompositeStrategy([
        ThresholdStrategy(15.0, 30.0),
        SpikeStrategy(max_delta=10.0),
    ]),
)
# humidity: только порог
processor.set_strategy("humidity", ThresholdStrategy(30.0, 70.0))
# pressure: только скачок
processor.set_strategy("pressure", SpikeStrategy(max_delta=50.0))

# загрузка данных из разных источников 
for source in [CsvDataSource("data.csv"), JsonDataSource("data.json")]:
    processor.push_many(source.read_data())

print(f"В очереди измерений: {processor.pending_count}")

# обработка потока
results = processor.process_stream()

print("\n=== Результаты обработки ===")
for r in results:
    print(f"{r.measurement} -> [{r.status}] ({r.strategy_name}) {r.message}")

print("\n=== Сводка ===")
print(processor.stats())

# демонстрация поиска/удаления стратегии по ключу (dict)
print("\nСтратегия для 'pressure':", processor.find_strategy("pressure").name())
print("Удалена 'humidity':", processor.remove_strategy("humidity"))
print("Стратегия для 'humidity':", processor.find_strategy("humidity"))
