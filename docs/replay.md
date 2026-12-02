# Dataset addition and historical replay

Group 21 · Shengyong Zhang · 2026-11-18

`AirQualityDataset.__str__()` reports source, dimensions, UTC coverage and missing-value counts, including empty datasets. Dataset addition joins time segments of the same measurement stream. Both inputs must have identical source labels, sensor IDs, feature names, unit labels and coordinates. Sensor and feature axes are aligned by name to the left input. Unit conversion, calibration and spatial matching must be explicit preprocessing decisions.

`earlier + later` returns a new dataset with independent reading and coordinate arrays and a sorted union of timestamps. Identical overlapping observations, including matching NaNs, appear once. Any conflicting overlap raises `SchemaError`; a missing reading and a populated reading are also a conflict. Addition preserves gaps rather than manufacturing new observation times. Different sources or different sensor sets must be compared through their published tables rather than added.

`chronological_replay(hourly)` yields `(timestamp, observation_dict)` pairs. It checks the supplied order, unique columns, unique UTC timestamps and hourly boundaries when iteration begins. It rejects ambiguous data rather than sorting or deduplicating it silently. Invalid raw concentrations and their quality flags remain available. It does not fill timestamp gaps.

`rolling_replay(hourly, window_hours=6)` uses `collections.deque(maxlen=window_hours)`. Each `ReplayWindow` contains the current `timestamp`, an independent `observations` DataFrame and an `expired_timestamps` tuple. Records at or before `current - window_hours` leave before the current observation enters. Consequently every window covers `(current - window_hours, current]` and contains only observations already available at that historical time. The table keeps preprocessing metadata, including the provisional timestamp label.

Six continuous hourly steps grow the default queue from one to six observations. On the seventh step, the first observation expires and the seventh enters. Across gaps, all records outside the elapsed-time window expire even when the queue has fewer than six samples. Row count alone is not a completeness guarantee. Missing or invalid values are retained; consumers must check validity flags before calculating a trend or creating model inputs. These windows describe hourly concentrations, not official daily AQI.

```python
from airquality import rolling_replay

for step in rolling_replay(hourly.iloc[:8], window_hours=6):
    print(step.timestamp, len(step.observations), step.expired_timestamps)
    available_history = step.observations
```

The root `main.ipynb` and `python code/main.py` demonstrate this behavior with the packaged real observations. The hourly table also exposes supported PurpleAir `humidity`, `temperature` and `pressure` fields, their `_raw` readings and `_valid` flags. Humidity outside 0–100 percent, nonpositive pressure, temperature below absolute zero in degrees Fahrenheit, and nonfinite values are masked in the usable columns. These are basic input checks, not calibration or weather-station validation. Raw readings are retained. Units are recorded in `hourly.attrs['environmental_units']`. Wind is unavailable in the supplied PurpleAir schema and is not invented.

See [setup](setup.md) for portable paths and kernel installation, [data format](data_format.md) for the shared dataset interface, and [EPA preprocessing](epa_data.md) for reference selection and daily completeness.

## Week 3 prediction connection

`airquality.replay.replay_forecasts` feeds the deque history into the
fitted model. It never supplies target labels. The notebook checks all 96
predictions at 48 consecutive holdout origins against matching batch forecasts.
Window bounds and expired counts are exported. See [reproduction](reproduction.md).
