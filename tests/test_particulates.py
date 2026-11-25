"""Tests for particulate inheritance and measurement validation.

Author: Christina Bennett
Group: 21, CPE551

Numerical readings below are controlled test examples, not observations.
"""

import sys
from pathlib import Path

import pytest

# Import the same package used by the program.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

from airquality.particulates import (
    ParticulateSubstrate,
    PM25FRM,
    PM25NonFRM,
    PMcMass,
    PM25Speciation,
    PurpleAirPM25,
    create_measurement_types,
)


@pytest.fixture
def measurement_types():
    """Construct instances of all four required subclasses and PurpleAir."""
    return [
        PM25FRM(),
        PM25NonFRM(),
        PMcMass(),
        PM25Speciation(
            "Sulfate PM2.5 LC",
            "88403",
            "Micrograms/cubic meter (LC)",
        ),
        # This unit string is a controlled fixture, not a loader assertion.
        PurpleAirPM25("pm2.5_atm", "ug/m3"),
    ]


@pytest.mark.parametrize("position", range(5))
def test_inherited_validation_and_averaging(measurement_types, position):
    """Each subclass inherits working validation and averaging methods."""
    measurement = measurement_types[position]

    assert isinstance(measurement, ParticulateSubstrate)

    value = measurement.validate_measurement(
        15.9,
        measurement.source,
        measurement.measurement_id,
        measurement.units,
    )
    assert value == 15.9

    average = measurement.average_measurements(
        [10, 20, 30],
        measurement.source,
        measurement.measurement_id,
        measurement.units,
    )
    assert average == 20.0
    assert measurement.measurement_id in str(measurement)


@pytest.mark.parametrize("position, expected_code", [
    (0, "88101"),
    (1, "88502"),
    (2, "86101"),
    (3, "88403"),
])
def test_epa_parameter_identities(measurement_types, position, expected_code):
    """EPA subclasses retain their distinct parameter identities."""
    measurement = measurement_types[position]

    assert measurement.source == "EPA"
    assert measurement.measurement_id == expected_code


@pytest.mark.parametrize("position", [0, 1, 4])
def test_pm25_mass_types_are_accepted(measurement_types, position):
    """Fine-particle mass types can identify themselves as PM2.5 mass."""
    measurement = measurement_types[position]

    assert measurement.require_pm25_mass() == measurement.measurement_id


@pytest.mark.parametrize("position", [2, 3])
def test_coarse_mass_and_speciation_are_not_pm25_mass(
    measurement_types, position
):
    """Coarse mass and chemical components cannot replace total PM2.5 mass."""
    with pytest.raises(ValueError):
        measurement_types[position].require_pm25_mass()


@pytest.mark.parametrize("position", range(5))
@pytest.mark.parametrize("field", ["source", "measurement_id", "units"])
def test_incompatible_metadata_is_rejected(
    measurement_types, position, field
):
    """Every subclass rejects a different source, identifier, or unit."""
    measurement = measurement_types[position]
    metadata = {
        "source": measurement.source,
        "measurement_id": measurement.measurement_id,
        "units": measurement.units,
    }
    metadata[field] = "incompatible"

    with pytest.raises(ValueError):
        measurement.validate_measurement(10, **metadata)


def test_speciation_component_name_is_checked():
    """A matching parameter does not excuse a different component name."""
    measurement = PM25Speciation(
        "Sulfate PM2.5 LC", "88403", "Micrograms/cubic meter (LC)"
    )

    assert measurement.validate_component(
        2.5,
        "Sulfate PM2.5 LC",
        "88403",
        "Micrograms/cubic meter (LC)",
    ) == 2.5

    with pytest.raises(ValueError):
        measurement.validate_component(
            2.5,
            "Different component",
            "88403",
            "Micrograms/cubic meter (LC)",
        )


@pytest.mark.parametrize("parameter_code", ["88101", "88502", "86101"])
def test_speciation_rejects_separate_mass_parameters(parameter_code):
    """Known mass parameters must use their corresponding mass classes."""
    with pytest.raises(ValueError):
        PM25Speciation(
            "Component", parameter_code, "Micrograms/cubic meter (LC)"
        )


def test_purpleair_retains_feature_identity():
    """PurpleAir uses its feature name rather than an EPA parameter code."""
    measurement = PurpleAirPM25("pm2.5_atm", "ug/m3")

    assert measurement.source == "PurpleAir"
    assert measurement.measurement_id == "pm2.5_atm"

    with pytest.raises(ValueError):
        measurement.validate_measurement(
            10, "PurpleAir", "88502", "ug/m3"
        )


def test_unsupported_purpleair_feature_is_rejected():
    """The PM2.5 class must reject a non-PM2.5 feature."""
    with pytest.raises(ValueError):
        PurpleAirPM25("temperature", "degrees")


@pytest.mark.parametrize("value", ["bad", None, True])
def test_nonnumeric_concentrations_are_rejected(value):
    """Concentrations must be numeric and must exclude booleans."""
    measurement = PM25FRM()

    with pytest.raises(TypeError):
        measurement.validate_measurement(
            value, "EPA", "88101", measurement.units
        )


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_invalid_numeric_concentrations_are_rejected(value):
    """Enforce the module's finite, nonnegative concentration policy."""
    measurement = PM25FRM()

    with pytest.raises(ValueError):
        measurement.validate_measurement(
            value, "EPA", "88101", measurement.units
        )


def test_empty_measurements_are_rejected():
    """An empty sequence must not produce a concentration average."""
    measurement = PM25FRM()

    with pytest.raises(ValueError):
        measurement.average_measurements(
            [], "EPA", "88101", measurement.units
        )


def test_instance_creation_function():
    """The factory constructs all five objects from supplied metadata."""
    objects = create_measurement_types(
        speciation_name="Sulfate PM2.5 LC",
        speciation_code="88403",
        speciation_units="Micrograms/cubic meter (LC)",
        purpleair_feature="pm2.5_atm",
        purpleair_units="ug/m3",
    )

    expected_types = {
        "pm25_frm": PM25FRM,
        "pm25_non_frm": PM25NonFRM,
        "pmc_mass": PMcMass,
        "pm25_speciation": PM25Speciation,
        "purpleair_pm25": PurpleAirPM25,
    }

    assert objects.keys() == expected_types.keys()

    for name, expected_type in expected_types.items():
        assert isinstance(objects[name], expected_type)