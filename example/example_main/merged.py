# >>> Start of 1.py
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from src.network.network_analyzer import NetworkAnalyzer


def main():
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    analyzer = NetworkAnalyzer(registry)


    print(loader.load_network(feeder="south_hero"))
    print(analyzer.get_component_count(component_type="buses"))
    print(analyzer.get_component_count(component_type="lines"))
    print(analyzer.get_component_count(component_type="transformers"))


if __name__ == "__main__":
    main()

# >>> End of 1.py

# >>> Start of 2.py
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from src.network.network_analyzer import NetworkAnalyzer


def main():
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    analyzer = NetworkAnalyzer(registry)

    print(loader.load_load(feeder="south_hero", timestamp="2025-03-19 20:00:00"))
    print(loader.load_solar(timestamp="2025-03-19 20:00:00", latitude=44.64, longitude=-73.30))
    print(loader.load_network(feeder="south_hero"))
    print(analyzer.calculate_total_power(power_type="load"))
    print(analyzer.calculate_total_power(power_type="solar"))

if __name__ == "__main__":
    main()

# >>> End of 2.py

# >>> Start of 3.py
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from src.network.network_analyzer import NetworkAnalyzer


def main():
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    analyzer = NetworkAnalyzer(registry)

    print(loader.load_network(feeder="south_hero"))
    print(analyzer.get_bus_voltages(limit=12))

if __name__ == "__main__":
    main()

# >>> End of 3.py

# >>> Start of 4.py
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from src.network.network_analyzer import NetworkAnalyzer


def main():
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    analyzer = NetworkAnalyzer(registry)

    print(loader.load_network(feeder="south_hero"))
    print(analyzer.export_data_to_file(export_type="bus_voltages", file_format="json"))
    print(analyzer.get_bus_voltages(limit=10))

if __name__ == "__main__":
    main()

# >>> End of 4.py

# >>> Start of 5.py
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
    print(simulator.build_constraints(analysis_type="infeasibility_l1"))
    print(simulator.set_voltage_limits(default_vmin_pu=0.93, default_vmax_pu=1.07, exception_bus_ids=["4", "19", "42"], exception_vmin_pu=0.98, exception_vmax_pu=1.02))
    print(simulator.set_transformer_loading_limits(rating_multiplier=1.10))
    print(simulator.build_objective(analysis_type="infeasibility_l1"))
    print(simulator.solve())
    print(simulator.update_bus_infeasible_currents(analysis_type="infeasibility_l1"))
    print(analyzer.plot_network_data(plot_type="infeasibility", feeder="south_hero"))
    print(simulator.update_network_voltages())
    print(analyzer.export_data_to_file(export_type="voltages", file_format="csv"))


if __name__ == "__main__":
    main()

# >>> End of 5.py

# >>> Start of 6.py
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

# >>> End of 6.py

# >>> Start of 7.py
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
    print(simulator.build_constraints(analysis_type="dhc_linf"))
    print(simulator.set_transformer_loading_limits(rating_multiplier=1.10))
    print(simulator.build_objective(analysis_type="dhc_linf"))
    print(simulator.solve())
    print(simulator.update_network_voltages())
    print(analyzer.plot_network_data(plot_type="voltage", feeder="south_hero"))


if __name__ == "__main__":
    main()

# >>> End of 7.py

# >>> Start of 8.py
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SRC_DIR = ROOT_DIR / "src"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from src.network.network_analyzer import NetworkAnalyzer


def main():
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    analyzer = NetworkAnalyzer(registry)

    print(loader.load_network(feeder="south_hero"))
    print(analyzer.export_data_to_file(export_type="nodes", file_format="json"))


if __name__ == "__main__":
    main()
# >>> End of 8.py

# >>> Start of 9.py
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
    print(simulator.build_constraints(analysis_type="infeasibility_l1"))
    print(simulator.build_objective(analysis_type="infeasibility_l1"))
    print(simulator.solve(tolerance=1e-3))
    print(simulator.update_bus_infeasible_currents(analysis_type="infeasibility_l1"))
    print(analyzer.list_top_buses(metric="infeasibility", top_k=8))
    print(analyzer.plot_network_data(plot_type="infeasibility", feeder="south_hero"))


if __name__ == "__main__":
    main()
# >>> End of 9.py

# >>> Start of 10.py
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
    print(simulator.build_constraints(analysis_type="infeasibility_l2"))
    print(simulator.set_voltage_limits(default_vmin_pu=0.90, default_vmax_pu=1.10, exception_bus_ids=["5", "10", "30"],exception_vmin_pu=0.95, exception_vmax_pu=1.05))
    print(simulator.set_transformer_loading_limits(rating_multiplier=1.10))
    print(simulator.build_objective(analysis_type="infeasibility_l2"))
    print(simulator.solve())
    print(simulator.update_bus_infeasible_currents(analysis_type="infeasibility_l2"))
    print(simulator.update_network_voltages())
    print(analyzer.plot_network_data(plot_type="voltage", feeder="south_hero"))
    print(analyzer.plot_network_data(plot_type="infeasibility", feeder="south_hero"))


if __name__ == "__main__":
    main()
# >>> End of 10.py

