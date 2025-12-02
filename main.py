import sys
from pathlib import Path
import config

# --- Setup system path ---
BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(SRC_DIR))

# --- Local Imports ---
from src.network.network_loader import NetworkLoader
from src.network.shared_registry import SharedRegistry
from network.network_simulator import NetworkSimulator


def main():
    # --- Initialization ---
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    network_key = "network:active"

    # --- Data Loading ---
    print("Loading AMI and solar data...")
    print(loader.load_load("2025-03-16 14:00:00", config.ami_csv))
    print(loader.load_solar("2025-03-16 14:00:00", 44.6453, -73.3023))

    print("\nLoading network model...")
    print(loader.load_network("south_hero"))

    # --- Dynamic Hosting Capacity (L1) ---
    print("\nRunning DHC L1 Analysis (sparse curtailment)...")
    network = registry.get(network_key)
    sim_dhc_l1 = NetworkSimulator(registry)
    sim_dhc_l1.network = network
    sim_dhc_l1.create_and_initialize_model()
    sim_dhc_l1.build_constraints("infeasibility_l2")
    # sim_dhc_l1.apply_voltage_bounds_constraints(
    #     vmin_pu=0.95,
    #     vmax_pu=1.05,
    #     special_load_ids=None,
    #     special_lo=0.97,
    #     special_up=1.01,
    # )

    # sim_dhc_l1.apply_cable_limits_constraints(line_limit_factor=1.10)
    # sim_dhc_l1.apply_transformer_limits_constraints(transformer_limit_factor=1.0)
    sim_dhc_l1.build_objective("infeasibility_l2")
    results_dhc_l1 = sim_dhc_l1.solve()
    sim_dhc_l1.update_network_voltages()
    sim_dhc_l1.update_loads_curtailed_power_l1()
    print("DHC L1 Analysis Complete.")


if __name__ == "__main__":
    main()
