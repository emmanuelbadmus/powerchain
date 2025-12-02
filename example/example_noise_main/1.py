import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.pv.pv_loader import PVLoader
from src.pv.pv_analyzer import PVAnalyzer
from src.pv.pv_powerflow import PVPowerflow


def main():
    loader = PVLoader()
    analyzer = PVAnalyzer()
    powerflow = PVPowerflow()

    print(loader.load_user_pv_model())
    print(loader.import_existing_pv_data(GEOJSON_PATH="{gis_file_path}", SUBSTATION="{substation_id}", FEEDER="{feeder_id}"))
    print(loader.load_existing_pv_data())
    print(analyzer.get_weather_data_for_PV())
    print(analyzer.compute_POA({"Start Date": "{date}", "End Date": "{date}", "Start Time": "{start_time}", "End Time": "{end_time}"}))
    print(analyzer.run_estimate_pv_parameters())
    print(powerflow.calculate_pv_flow())


if __name__ == "__main__":
    main()
