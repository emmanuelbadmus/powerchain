import builtins
import json
from pathlib import Path

# ============================================================
# Debug / Mode Flags
# ============================================================
DEBUG_MODE = True          # True for debugging, False for production
ENABLE_TOOL_DESCRIPTIONS = False
ENABLE_WORKFLOW = False
USE_EMBEDDING_MATCHER = False
ENABLE_RAG = False

# ============================================================
# Base Directories
# ============================================================
BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "Input_data"
OUTPUT_DIR = BASE_DIR / "Output_data"
PV_DIR = BASE_DIR / "src" / "PV_components"
VEC_path = INPUT_DIR / "geojson"

# ============================================================
# Workflow / RAG
# ============================================================
workflow_file = INPUT_DIR / "workflow" / "merged.json"
# workflow_file = INPUT_DIR / "workflow" / "merged_with_noise.json"
# workflow_file = INPUT_DIR / "workflow" / "merged_with_extra_noise.json"

rag_dir = INPUT_DIR / "rag_pdfs"

WORKFLOW = None
if ENABLE_WORKFLOW:
    try:
        with open(workflow_file) as f:
            WORKFLOW = json.load(f)
    except FileNotFoundError:
        WORKFLOW = None

# ============================================================
# Feeder Maps
# ============================================================
FEEDER_MAP = {
    "south_hero": INPUT_DIR / "south_hero" / "node.glm",
    "glover": INPUT_DIR / "glover" / "node.glm",
    "rochester": INPUT_DIR / "rochester" / "node.glm",
    "stowe": INPUT_DIR / "stowe" / "node.glm",
}

COORDINATES_MAP = {
    "south_hero": INPUT_DIR / "south_hero" / "Coordinates.csv",
    "glover": INPUT_DIR / "glover" / "Coordinates.csv",
    "rochester": INPUT_DIR / "rochester" / "Coordinates.csv",
    "stowe": INPUT_DIR / "stowe" / "Coordinates.csv",
}

AMI_MAP = {
    "south_hero": INPUT_DIR / "south_hero" / "AMI_data.csv",
    "glover": INPUT_DIR / "glover" / "AMI_data.csv",
    "rochester": INPUT_DIR / "rochester" / "AMI_data.csv",
    "stowe": INPUT_DIR / "stowe" / "AMI_data.csv",
}

# ============================================================
# Data Files
# ============================================================
load_profile_csv = INPUT_DIR / "load_schedule.csv"
gen_profile_csv = INPUT_DIR / "gen_schedule.csv"
log_profile_txt = INPUT_DIR / "Failed_timestep.txt"

voltage_profile_csv = INPUT_DIR / "south_hero" / "south_hero_Load_result.csv"
ami_csv = INPUT_DIR / "AMI_parquet" / "2025_03_16_SH_NET_March16_25_filtered_load_meters.csv"

Solar_irr_csv = INPUT_DIR / "PV_data" / "24-12-01_24-12-11_5sec_Filtered_Solar_Data.csv"
meter_geojson_file = VEC_path / "VEC_Online_Viewer_Private_WFL1_All_layers.gpkg"

# Output folder for curtailed power data
output_folder = OUTPUT_DIR / "curtailed_power"

# ============================================================
# PV Model Parameters
# ============================================================
irr_STC = 1000   # W/m²
T_STC = 25       # °C
alpha = 0        # Temperature coefficient if known

# Distance threshold to define "same building"
EPSILON_METERS = 3

# ============================================================
# Defaults
# ============================================================
default_substation = 29
default_feeder = 3

# ============================================================
# Dummy Inputs (for testing / development)
# ============================================================
dummy_pv_spec = {
    "Pmpp": 400,
    "Vmpp": 37.0,
    "Impp": 10.69,
    "Voc": 43.6,
    "Isc": 11.29,
    "pv_size": 1,
    "alpha": 0.004,
}

dummy_location = {
    "latitude": 37.7749,
    "longitude": -122.4194,
    "altitude": 30,
    "timezone": "EST",
}

dummy_query_summary = {
    "Pmpp": 400,
    "Vmpp": 37.0,
    "Impp": 10.69,
    "Voc": 43.6,
    "Isc": 11.29,
    "pv_size": 25,
    "latitude": 37.7749,
    "longitude": -122.4194,
    "altitude": 30,
    "timezone": "EST",
    "node_name": "R1-12-47-3_load_21_A",
    "pv_power": 10000,  # Power output of PV system at MPP (W)
}

# Example text query
dummy_query_text = "I want to install 10 kW of solar PV at location R1-12-47-3_load_21_A."
