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

    print(loader.load_solar(timestamp="2025-03-19 20:00:00", latitude=44.64, longitude=-73.30))
    print(loader.load_load(feeder="south_hero", timestamp="2025-03-19 20:00:00"))
    print(loader.load_network(feeder="south_hero"))

    print(simulator.create_and_initialize_model())
    print(simulator.build_constraints(analysis_type="dhc_l2"))
    print(simulator.set_cable_current_limits(rating_multiplier=1.12))
    print(simulator.set_transformer_loading_limits(rating_multiplier=1.05))
    print(simulator.build_objective(analysis_type="dhc_l2"))
    print(simulator.solve(solver="ipopt", tolerance=5e-05, max_iter=75))

    print(simulator.update_network_voltages())
    print(simulator.update_loads_curtailed_power(analysis_type="dhc_l2"))

    print(analyzer.plot_network_data(plot_type="voltage", feeder="south_hero"))
    print(analyzer.list_top_buses(metric="curtailment", top_k=10))


if __name__ == "__main__":
    main()
