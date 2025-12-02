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
