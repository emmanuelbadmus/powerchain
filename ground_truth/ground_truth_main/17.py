import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from src.network.network_simulator import NetworkSimulator
from src.network.network_analyzer import NetworkAnalyzer


def main():
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    simulator = NetworkSimulator(registry)
    analyzer = NetworkAnalyzer(registry)

    print(loader.load_solar(timestamp="2025-03-16 12:00:00", latitude=44.71, longitude=-72.19))
    print(loader.load_load(feeder="glover", timestamp="2025-03-16 12:00:00"))
    print(loader.load_network(feeder="glover"))

    print(simulator.create_and_initialize_model())
    print(simulator.build_constraints(analysis_type="dhc_l2"))
    print(simulator.build_objective(analysis_type="dhc_l2"))
    print(simulator.solve(tolerance=1e-2, max_iter=100))
    print(simulator.update_network_voltages())
    print(analyzer.export_data_to_file(export_type="voltages", file_format="csv"))


if __name__ == "__main__":
    main()
