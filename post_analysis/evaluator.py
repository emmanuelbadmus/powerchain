import json
import csv
import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
from collections import defaultdict

# --- UPDATED: Define a robust BASE_DIR pointing to the project root ---
BASE_DIR = Path(__file__).resolve().parent.parent

# --- Gold Standard Coordinates ---
# A single source of truth for the canonical coordinates of each feeder.
CANONICAL_COORDINATES = {
    "stowe":      {"lat": 44.48, "lon": -72.70},
    "rochester":  {"lat": 43.87, "lon": -72.81},
    "south_hero": {"lat": 44.65, "lon": -73.30},
    "glover":     {"lat": 44.71, "lon": -72.19},
}

# --- NEW: Define tools that change the simulation state ---
# Extra calls to these tools are considered harmful and will result in a failure.
STATE_CHANGING_TOOLS = {
    # "set_transformer_loading_limits",
    # "set_cable_current_limits",
    # "set_voltage_limits",
}

# --- Core Comparison Logic ---

def format_workflow_to_string(workflow: List[Dict]) -> str:
    """Formats a workflow list into a compact, readable, comma-separated string."""
    if not workflow:
        return ""
    
    call_strings = []
    for step in workflow:
        tool_name = step.get("name", "unknown_tool")
        args = step.get("arguments", {})
        # Format arguments into key='value' strings, using repr for correct quoting
        arg_strings = sorted([f"{k}={repr(v)}" for k, v in args.items()])
        call_strings.append(f"{tool_name}({', '.join(arg_strings)})")
        
    return ", ".join(call_strings)

def are_coords_close(agent_args: Dict, ref_feeder: str, tolerance: float = 1.0) -> bool:
    """Checks if the agent's lat/lon are within tolerance of the canonical coordinates."""
    if not ref_feeder or not (gold_coords := CANONICAL_COORDINATES.get(ref_feeder)):
        return False
    try:
        agent_lat = float(agent_args.get("latitude", "nan"))
        agent_lon = float(agent_args.get("longitude", "nan"))
        return abs(agent_lat - gold_coords["lat"]) <= tolerance and abs(agent_lon - gold_coords["lon"]) <= tolerance
    except (ValueError, TypeError):
        return False

def args_equal(agent_args: Dict, ref_args: Dict, tool_name: str, ref_feeder: str) -> Tuple[bool, str]:
    """
    Compares two argument dictionaries with special handling for specific tools.
    """
    agent_args = agent_args.copy()
    ref_args = ref_args.copy()

    # --- Special Case Logic ---
    if tool_name == "solve":
        if not ref_args: return True, "" # If GT is empty, agent can use any defaults.
        # Otherwise, fall through to the strict check below, but only for keys in GT.
        if not set(ref_args.keys()).issubset(set(agent_args.keys())):
            missing = set(ref_args.keys()) - set(agent_args.keys())
            return False, f"keys mismatch - missing required: {missing}"
        # Filter agent args to only those in ref_args for comparison
        agent_args = {k: v for k, v in agent_args.items() if k in ref_args}

    elif tool_name == "load_solar":
        if not are_coords_close(agent_args, ref_feeder):
            return False, f"coordinates not close to canonical for feeder '{ref_feeder}'"
        # Remove coords to compare other arguments (like timestamp) strictly
        for k in ['latitude', 'longitude']:
            agent_args.pop(k, None); ref_args.pop(k, None)
            
    elif tool_name == "get_bus_voltages":
        # The agent can explicitly pass `None` for optional args.
        # If the GT omits them, we should ignore the `None` values from the agent.
        for key in list(agent_args.keys()):
            if agent_args[key] is None and key not in ref_args:
                agent_args.pop(key)

    # --- General Case: Strict comparison for all other tools ---
    if set(agent_args.keys()) != set(ref_args.keys()):
        missing = set(ref_args.keys()) - set(agent_args.keys())
        extra = set(agent_args.keys()) - set(ref_args.keys())
        return False, f"keys mismatch - missing: {missing or 'none'}, extra: {extra or 'none'}"

    for key, ref_val in ref_args.items():
        agent_val = agent_args.get(key)
        try: # Numeric comparison
            if abs(float(agent_val) - float(ref_val)) > 1e-2:
                return False, f"value mismatch for key '{key}': expected '{ref_val}', got '{agent_val}'"
        except (ValueError, TypeError): # String/other comparison
            if str(agent_val).lower() != str(ref_val).lower():
                return False, f"value mismatch for key '{key}': expected '{ref_val}', got '{agent_val}'"
    return True, ""

def analyze_workflow_diff(agent_wf: List[Dict], ref_wf: List[Dict]) -> Tuple[bool, str]:
    """
    Provides a detailed, specific reason for mismatches between workflows.
    This function now checks for three conditions:
    1. Did the agent miss any required steps from the ground truth?
    2. Did the agent use a harmful "state-changing" tool that wasn't required?
    3. Were the arguments for a required tool incorrect?
    """
    if not ref_wf:
        # If the ground truth is empty, any state-changing call is harmful.
        harmful_extras = [s for s in agent_wf if s.get("name") in STATE_CHANGING_TOOLS]
        if harmful_extras:
            names = sorted([f"`{s.get('name')}`" for s in harmful_extras])
            return False, f"harmful_extra_call({', '.join(names)})"
        return True, ""

    ref_feeder = next((s.get("arguments", {}).get("feeder") for s in ref_wf if s.get("name") == "load_network"), None)
    
    unmatched_ref = list(ref_wf)
    unmatched_agent = list(agent_wf)
    
    # First pass: find and remove all exact matches.
    i = 0
    while i < len(unmatched_agent):
        agent_step = unmatched_agent[i]
        match_idx = -1
        for j, ref_step in enumerate(unmatched_ref):
            is_eq, _ = args_equal(agent_step.get("arguments",{}), ref_step.get("arguments",{}), agent_step.get("name"), ref_feeder)
            if agent_step.get("name") == ref_step.get("name") and is_eq:
                match_idx = j
                break
        if match_idx != -1:
            unmatched_ref.pop(match_idx)
            unmatched_agent.pop(i)
        else:
            i += 1
    
    # --- UPDATED LOGIC ---
    # After matching, check remaining steps.
    # `unmatched_ref` contains missed steps. `unmatched_agent` contains extra steps.
    reasons = []

    # Condition 1: Check if the agent missed required steps.
    if unmatched_ref:
        temp_agent_for_reasoning = list(unmatched_agent)
        still_unmatched_ref = []
        for ref_step in unmatched_ref:
            found_name = False
            for i, agent_step in enumerate(temp_agent_for_reasoning):
                if ref_step.get("name") == agent_step.get("name"):
                    # The tool was called, but args were wrong.
                    _, reason_str = args_equal(agent_step.get("arguments",{}), ref_step.get("arguments",{}), ref_step.get("name"), ref_feeder)
                    reasons.append(f"args_mismatch({ref_step['name']}): {reason_str}")
                    temp_agent_for_reasoning.pop(i)
                    found_name = True
                    break
            if not found_name:
                # The tool was never called.
                still_unmatched_ref.append(ref_step)
        
        if still_unmatched_ref:
            missing_names = sorted([f"`{s.get('name')}`" for s in still_unmatched_ref])
            reasons.append(f"missing_tool({', '.join(missing_names)})")

        return False, ", ".join(sorted(reasons))

    # Condition 2: Check if the agent made harmful extra calls.
    # This runs only if all required steps were met.
    harmful_extras = [step for step in unmatched_agent if step.get("name") in STATE_CHANGING_TOOLS]
    if harmful_extras:
        extra_names = sorted([f"`{s.get('name')}`" for s in harmful_extras])
        return False, f"harmful_extra_call({', '.join(extra_names)})"

    # If all checks pass, the workflow is a success.
    return True, ""


def exact_match(agent_wf: List[Dict], ref_wf: List[Dict]) -> bool:
    """Checks for a perfect, step-for-step match."""
    if len(agent_wf) != len(ref_wf): return False
    ref_feeder = next((s.get("arguments", {}).get("feeder") for s in ref_wf if s.get("name") == "load_network"), None)
    
    for agent_step, ref_step in zip(agent_wf, ref_wf):
        tool_name = agent_step.get("name")
        if tool_name != ref_step.get("name"): return False
        is_eq, _ = args_equal(agent_step.get("arguments",{}), ref_step.get("arguments",{}), tool_name, ref_feeder)
        if not is_eq: return False
    return True

# --- Main Evaluator Class ---
class Evaluator:
    def __init__(self, results_dir: Path, gts_dir: Path):
        self.results_dir = results_dir
        self.gts_dir = gts_dir
        self.results: List[Dict[str, Any]] = []

    def run(self):
        result_files = list(self.results_dir.glob("**/*.json"))
        if not result_files:
            print(f"Error: No result files found in '{self.results_dir}'.")
            return
        print(f"Found {len(result_files)} result files. Starting evaluation...")
        for res_path in result_files:
            self.evaluate_one(res_path)
        print("Evaluation complete.")

    def evaluate_one(self, result_path: Path):
        try:
            agent_data = json.loads(result_path.read_text(encoding="utf-8"))
            prompt_id = result_path.parts[-2]
            gt_path = self.gts_dir / f"{prompt_id}.json"
            if not gt_path.exists(): return

            ref_data = json.loads(gt_path.read_text(encoding="utf-8"))
            agent_wf, ref_wf = agent_data.get("workflow", []), ref_data.get("workflow", [])
            
            success, reason = analyze_workflow_diff(agent_wf, ref_wf)
            precision = exact_match(agent_wf, ref_wf)
            agent_workflow_str = format_workflow_to_string(agent_wf)
            
            metrics = agent_data.get("metrics", {})
            metrics.update({
                'id': agent_data.get('id'), 'prompt_id': prompt_id,
                'success': 1 if success else 0, 'precision': 1 if precision else 0,
                'failure_reason': reason, 
                'ref_tool_calls': len(ref_wf),
                'agent_workflow': agent_workflow_str,
            })
            self.results.append(metrics)
        except Exception as e:
            print(f"Failed to process file {result_path}. Error: {e}")

    def export_summary(self, save_dir: Path):
        if not self.results:
            print("No results to export."); return
            
        save_dir.mkdir(parents=True, exist_ok=True)
        per_run_path = save_dir / "per_run_results.csv"
        fieldnames = [
            'id', 'mode', 'client', 'model', 'prompt_id', 'success', 'precision', 
            'prompt_tokens', 'completion_tokens', 'cached_tokens', 
            'llm_duration_sec', 'tool_calls', 'ref_tool_calls', 'failure_reason',
            'agent_workflow'
        ]
        
        sorted_results = sorted(self.results, key=lambda x: x.get('id', ''))
        processed_results = [{key: res.get(key, '') for key in fieldnames} for res in sorted_results]

        with open(per_run_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(processed_results)
        print(f"Detailed per-run results saved to: {per_run_path}")

        summary = defaultdict(lambda: {'runs': 0, 'success': 0, 'precision': 0, 'tool_calls': 0})
        for res in self.results:
            key = (res['mode'], f"{res['client']}-{res['model']}")
            agg = summary[key]
            agg.update({
                'runs': agg['runs'] + 1, 'success': agg['success'] + res['success'],
                'precision': agg['precision'] + res['precision'],
                'tool_calls': agg['tool_calls'] + res.get('tool_calls', 0)
            })

        modes = sorted(list(set(res['mode'] for res in self.results)))
        model_slugs = sorted(list(set(f"{res['client']}-{res['model']}" for res in self.results)))

        for mode in modes:
            print(f"\n--- Summary for Mode: {mode} ---")
            header = f"{'Metric':<20}" + "".join([f"{slug:>20}" for slug in model_slugs])
            print(header); print("-" * len(header))
            
            def get_data(m, s): return summary.get((m, s), {'runs': 0})
            
            s_rates = [d['success'] / d['runs'] if d['runs'] > 0 else 0 for s in model_slugs if (d := get_data(mode, s))]
            p_rates = [d['precision'] / d['runs'] if d['runs'] > 0 else 0 for s in model_slugs if (d := get_data(mode, s))]
            avg_calls = [d['tool_calls'] / d['runs'] if d['runs'] > 0 else 0 for s in model_slugs if (d := get_data(mode, s))]

            print(f"{'Success Rate':<20}" + "".join([f"{rate:>20.1%}" for rate in s_rates]))
            print(f"{'Precision Rate':<20}" + "".join([f"{rate:>20.1%}" for rate in p_rates]))
            print(f"{'Avg Tool Calls':<20}" + "".join([f"{calls:>20.2f}" for calls in avg_calls]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate agent performance against ground truth workflows.")
    # --- UPDATED: Default paths are now absolute, based on the project root ---
    parser.add_argument("--results_dir", default=BASE_DIR / "output" / "agent_runs", help="Directory containing the agent's JSON reports.")
    parser.add_argument("--gts_dir", default=BASE_DIR / "ground_truth" / "ground_truth_workflow", help="Directory containing the ground truth JSON files for each prompt.")
    parser.add_argument("--save_dir", default=BASE_DIR / "output" / "evaluation", help="Directory to save the final CSV reports.")
    args = parser.parse_args()

    gts_path, results_path = Path(args.gts_dir), Path(args.results_dir)

    if not gts_path.exists(): sys.exit(f"Error: Ground truth directory not found at '{gts_path}'.")
    if not results_path.exists(): sys.exit(f"Error: Agent results directory not found at '{results_path}'.")

    evaluator = Evaluator(results_dir=results_path, gts_dir=gts_path)
    evaluator.run()
    evaluator.export_summary(save_dir=Path(args.save_dir))
