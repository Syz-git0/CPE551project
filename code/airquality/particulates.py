"""Particulate measurement types and shared measurement validation.

Author: Christina Bennett
Group: 21 CPE551

EPA parameter codes identify EPA measurement types. PurpleAir feature names
identify PurpleAir measurement types. Neither identifier is substituted
for the other.

PMc represents coarse particulate mass. PM2.5 speciation represents chemical
composition. Neither is interchangeable with total PM2.5 mass.
"""

from math import isfinite
from numbers import Real
from statistics import mean


class ParticulateSubstrate:
    """Store measurement metadata and validate compatible concentrations."""

    is_pm25_mass = False

    def __init__(self, source, measurement_id, name, units):
        """Initialize identifiers and units supplied by the data source."""
        metadata = {
            "source": source,
            "measurement_id": measurement_id,
            "name": name,
            "units": units,
        }

        for field, value in metadata.items():
            if not isinstance(value, str):
                raise TypeError(f"{field} must be a string.")
            if not value.strip():
                raise ValueError(f"{field} must not be empty.")

        self.source = source.strip()
        self.measurement_id = measurement_id.strip()
        self.name = name.strip()
        self.units = units.strip()

    def validate_measurement(self, value, source, measurement_id, units):
        """Return a concentration after checking its metadata and value.

        This module rejects negative concentrations. Original source
        records are not modified.
        """
        expected = (self.source, self.measurement_id, self.units)
        received = (source, measurement_id, units)

        # Matching units alone does not establish measurement compatibility.
        if received != expected:
            raise ValueError(
                f"Incompatible measurement metadata: "
                f"expected {expected!r}; received {received!r}."
            )

        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError("Concentration must be numeric, excluding booleans.")

        try:
            concentration = float(value)
        except (OverflowError, ValueError) as error:
            raise ValueError("Concentration cannot be represented.") from error

        if not isfinite(concentration) or concentration < 0:
            raise ValueError("Concentration must be finite and nonnegative.")

        return concentration

    def average_measurements(self, readings, source, measurement_id, units):
        """Validate and average concentrations from one measurement stream.

        The caller selects the monitor and time period and checks gaps,
        duplicates, qualifiers, and completeness before using this method.
        """
        if isinstance(readings, (str, bytes, dict, set, frozenset)):
            raise TypeError("readings must be an ordered iterable of numbers.")

        values = [
            self.validate_measurement(value, source, measurement_id, units)
            for value in readings
        ]

        if not values:
            raise ValueError("At least one concentration is required.")

        return mean(values)

    def require_pm25_mass(self):
        """Reject a measurement type that cannot represent total PM2.5 mass."""
        if not self.is_pm25_mass:
            raise ValueError(
                f"{self.name} is not a total PM2.5 mass measurement."
            )
        return self.measurement_id

    def __str__(self):
        """Describe the source, measurement identity, and units."""
        return (
            f"{self.name} | source={self.source} | "
            f"measurement={self.measurement_id} | units={self.units}"
        )


class PM25FRM(ParticulateSubstrate):
    """Represent EPA parameter 88101, PM2.5 FRM/FEM mass."""

    is_pm25_mass = True

    def __init__(self):
        """Initialize the EPA parameter and local-condition mass units."""
        super().__init__(
            source="EPA",
            measurement_id="88101",
            name="PM2.5 FRM/FEM mass",
            units="Micrograms/cubic meter (LC)",
        )


class PM25NonFRM(ParticulateSubstrate):
    """Represent EPA parameter 88502, non-FRM/FEM PM2.5 mass."""

    is_pm25_mass = True

    def __init__(self):
        """Initialize the EPA parameter without assigning it to PurpleAir."""
        super().__init__(
            source="EPA",
            measurement_id="88502",
            name="PM2.5 non-FRM/FEM mass",
            units="Micrograms/cubic meter (LC)",
        )


class PMcMass(ParticulateSubstrate):
    """Represent coarse PM10-2.5 mass, distinct from fine PM2.5 mass."""

    def __init__(self):
        """Initialize EPA coarse-particulate parameter 86101."""
        super().__init__(
            source="EPA",
            measurement_id="86101",
            name="Coarse particulate mass (PM10-2.5)",
            units="Micrograms/cubic meter (LC)",
        )


class PM25Speciation(ParticulateSubstrate):
    """Represent an individual chemical component of PM2.5."""

    def __init__(self, component_name, parameter_code, units):
        """Retain the actual component metadata supplied by the EPA loader."""
        super().__init__(
            source="EPA",
            measurement_id=parameter_code,
            name=component_name,
            units=units,
        )

        if self.measurement_id in {"88101", "88502", "86101"}:
            raise ValueError("Use the corresponding mass class for this code.")

    def validate_component(
        self, value, component_name, parameter_code, units
    ):
        """Check the chemical component name and its measurement metadata."""
        if component_name != self.name:
            raise ValueError(
                f"Expected component {self.name!r}; "
                f"received {component_name!r}."
            )

        return self.validate_measurement(
            value, "EPA", parameter_code, units
        )


class PurpleAirPM25(ParticulateSubstrate):
    """Represent a selected PurpleAir PM2.5 feature without an EPA code."""

    is_pm25_mass = True
    allowed_features = frozenset({
        "pm2.5_atm",
        "pm2.5_alt",
        "pm2.5_cf_1",
    })

    def __init__(self, feature_name, units):
        """Initialize a supported feature using units from the dataset."""
        if feature_name not in self.allowed_features:
            raise ValueError(f"Unsupported PM2.5 feature: {feature_name!r}.")

        super().__init__(
            source="PurpleAir",
            measurement_id=feature_name,
            name=f"PurpleAir {feature_name}",
            units=units,
        )


def create_measurement_types(
    speciation_name,
    speciation_code,
    speciation_units,
    purpleair_feature,
    purpleair_units,
):
    """Construct instances using metadata supplied by the existing loaders.

    Speciation arguments come from the selected EPA component record.
    PurpleAir arguments come from the selected AirQualityDataset feature
    and its units mapping. This function does not load or alter data.
    """
    return {
        "pm25_frm": PM25FRM(),
        "pm25_non_frm": PM25NonFRM(),
        "pmc_mass": PMcMass(),
        "pm25_speciation": PM25Speciation(
            speciation_name, speciation_code, speciation_units
        ),
        "purpleair_pm25": PurpleAirPM25(
            purpleair_feature, purpleair_units
        ),
    }