"""
Defines classes for the following

Base class:
ParticulateSubstrate for shared metadata/validation

Subclasses specific to the type of particulate:
PM25FRM - total mass concentration of particles <= 2.5um
PM25NonFRM - PM2.5 mass data from unofficial monitors
PMcMass - Coarse particulate mass
PM25Speciation - Chemical components of PM2.5 mass

PMcMass and PM25Speciation is not an interchangeablePM2.5 mass target

"""
"""Concentration lookups and nearest-sensor searches."""

from math import asin, cos, radians, sin, sqrt
import pandas as pd

# input is the output of AirQualityDataset.from_purpleair() or AirQualityDataset.from_epa_hourly_csv()
class ParticulateSubstrate:
    def __init__(self, dataset):
        self.dataset = dataset

        self.sensor_ids = [
            str(sensor_id)
            for sensor_id in dataset.sensor_ids
        ]

        self.sensors = pd.DataFrame({
            "sensor_id": self.sensor_ids,
            "latitude": dataset.latitudes,
            "longitude": dataset.longitudes,
        })

    # return the last five values from the given sensor ID and time
    def previous_five(self, sensor_id, timestamp):
        """Return up to five earlier rows for the given sensor."""
        sensor_id = str(sensor_id)
        position = self.sensor_ids.index(sensor_id)
        timestamp = pd.Timestamp(timestamp)

        # Include every measurement stored in the dataset.
        rows = pd.DataFrame(
            self.dataset.values[position],
            index=self.dataset.timestamps,
            columns=self.dataset.feature_names,
        )

        rows = (
            rows.loc[rows.index < timestamp]
            .sort_index(kind="stable")
            .tail(5)
        )

        rows = rows.rename_axis("timestamp").reset_index()
        rows.insert(0, "sensor_id", sensor_id)

        return rows

# return the nearest sensor to the given sensor
def _nearest(sensors, sensor_id):
    """Return the nearest other sensor and distance in kilometers."""
    sensor_id = str(sensor_id)

    target = sensors[
        sensors["sensor_id"] == sensor_id
    ].iloc[0]

    latitude = radians(target["latitude"])
    longitude = radians(target["longitude"])

    closest = None
    shortest = float("inf")

    for _, sensor in sensors.sort_values("sensor_id").iterrows():
        if sensor["sensor_id"] == sensor_id:
            continue

        other_latitude = radians(sensor["latitude"])
        other_longitude = radians(sensor["longitude"])

        a = (
            sin((other_latitude - latitude) / 2) ** 2
            + cos(latitude)
            * cos(other_latitude)
            * sin((other_longitude - longitude) / 2) ** 2
        )

        distance = (
            6371.0088
            * 2
            * asin(sqrt(min(1.0, max(0.0, a))))
        )

        if distance < shortest:
            shortest = distance
            closest = {
                "sensor_id": sensor["sensor_id"],
                "distance_km": distance,
            }

    return closest


class PM25FRM(ParticulateSubstrate):
    measurement_type = "PM2.5 FRM/FEM mass"

    def nearest_sensor(self, sensor_id):
        return _nearest(self.sensors, sensor_id)


class PM25NonFRM(ParticulateSubstrate):
    measurement_type = "PM2.5 non-FRM/FEM mass"

    def nearest_sensor(self, sensor_id):
        return _nearest(self.sensors, sensor_id)


class PMcMass(ParticulateSubstrate):
    measurement_type = "PM10-2.5 coarse mass"

    def nearest_sensor(self, sensor_id):
        return _nearest(self.sensors, sensor_id)


class PM25Speciation(ParticulateSubstrate):
    measurement_type = "PM2.5 chemical components"

    def nearest_sensor(self, sensor_id):
        return _nearest(self.sensors, sensor_id)
