"""Run the formal validation demo: python code/forecast_demo.py."""

import argparse
import logging
from pathlib import Path

from airquality import AirQualityDataset
from airquality.forecast_demo import run_forecasting_demo


def main():
    """Run the validation demo for the selected sensor and output folder."""
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=root / "outputs/forecasting_validation")
    parser.add_argument("--sensor-id", default="147831")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    data = AirQualityDataset.from_purpleair(root / "data/PurpleAirSF-1H")
    result = run_forecasting_demo(data, output_folder=args.output, sensor_id=args.sensor_id)
    print(result["scores"].to_string(index=False))
    print(f"Boundary-excluded origins: {len(result['boundary_exclusions'])}")
    print(f"Saved to {args.output}; timestamps provisional; final test not evaluated.")


if __name__ == "__main__":
    main()
