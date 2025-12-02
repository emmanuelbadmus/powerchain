#!/usr/bin/env python3
"""
Combined analysis pipeline script.
To run, configure the variables in the `__main__` block at the bottom
and then execute the script directly: `python analysis_pipeline.py`
"""
import ast
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

# --- Constants ---
TOOL_CALL_PAT = re.compile(r"\[single_agent\]\s+Calling tool:\s+([A-Za-z0-9_]+)\((.*?)\)", re.DOTALL)
LLM_STATS_PAT = re.compile(r"Input Tokens:\s*(?P<input>[\d,]+)\s*(?:\|\s*Cached Tokens:\s*(?P<cached>[\d,]+)\s*)?\|\s*Output Tokens:\s*(?P<output>[\d,]+).*?\bTime Elapsed:\s*(?P<elapsed>[0-9.]+)", re.DOTALL)
CANONICAL_COORDINATES = {"stowe": {"lat": 44.48, "lon": -72.70}, "rochester": {"lat": 43.87, "lon": -72.81}, "south_hero": {"lat": 44.65, "lon": -73.30}, "glover": {"lat": 44.71, "lon": -72.19}}
STATE_CHANGING_TOOLS = {"set_transformer_loading_limits", "set_cable_current_limits", "set_voltage_limits"}
MODE_NAMES = {"m1": "ZeroCtx", "m2": "\\PCM", "m3": "\\PC", "m5": "\\PCM+RAG"}
PREFERRED_MODE_ORDER = ["m1", "m2", "m5", "m4_k1", "m4_k2", "m4_k3", "m4", "m4_k8", "m4_k10", "m4_k20", "m3"]
HEADER_METRICS = ["P@1", "P@5", "Pr"]
MODEL_NAME_MAP = {"gpt-4o-mini": "GPT-4o-mini", "o4-mini": "GPT-4o-mini", "gpt-4o": "GPT-4o", "qwen3-8b": "Qwen3-8B"}
COORDINATE_TOLERANCE = 1.0

# --- Log Parsing and Evaluation Logic ---
def _parse_single_log(log_content: str) -> dict:
    workflow = []
    for match in TOOL_CALL_PAT.finditer(log_content):
        name, args_str = match.groups()
        try:
            args = ast.literal_eval(args_str) if args_str.strip() else {}
        except (ValueError, SyntaxError):
            args = {"raw_args": args_str}
        workflow.append({"name": name, "arguments": args})

    llm_messages = [{"prompt_tokens": int(m.group("input").replace(",", "")), "completion_tokens": int(m.group("output").replace(",", "")), "cached_tokens": int(m.group("cached").replace(",", "")) if m.group("cached") else 0, "time_elapsed": float(m.group("elapsed"))} for m in LLM_STATS_PAT.finditer(log_content)]
    metrics = {"prompt_tokens": sum(m.get("prompt_tokens", 0) for m in llm_messages), "completion_tokens": sum(m.get("completion_tokens", 0) for m in llm_messages), "cached_tokens": sum(m.get("cached_tokens", 0) for m in llm_messages), "llm_duration_sec": sum(m.get("time_elapsed", 0.0) for m in llm_messages), "tool_calls": len(workflow)}
    return {"workflow": workflow, "metrics": metrics}

def _format_workflow_to_string(workflow: List[Dict]) -> str:
    if not workflow: return ""
    call_strings = [f"{step.get('name', 'unk')}({', '.join(sorted([f'{k}={repr(v)}' for k, v in step.get('arguments', {}).items()]))})" for step in workflow]
    return ", ".join(call_strings)

def _args_equal(agent_args: Dict, ref_args: Dict, tool_name: str, ref_feeder: str) -> Tuple[bool, str]:
    agent_args, ref_args = agent_args.copy(), ref_args.copy()
    if tool_name == "load_solar":
        try:
            agent_lat, agent_lon = float(agent_args.get("latitude", "nan")), float(agent_args.get("longitude", "nan"))
            if not (gc := CANONICAL_COORDINATES.get(ref_feeder)) or not (abs(agent_lat - gc["lat"]) <= COORDINATE_TOLERANCE and abs(agent_lon - gc["lon"]) <= COORDINATE_TOLERANCE):
                return False, f"coords not close to canonical for '{ref_feeder}'"
        except (ValueError, TypeError): return False, "non-numeric coordinates"
        for k in ['latitude', 'longitude']: agent_args.pop(k, None); ref_args.pop(k, None)

    if set(agent_args.keys()) != set(ref_args.keys()):
        missing, extra = set(ref_args.keys()) - set(agent_args.keys()), set(agent_args.keys()) - set(ref_args.keys())
        return False, f"keys mismatch - missing: {missing or 'none'}, extra: {extra or 'none'}"

    for key, ref_val in ref_args.items():
        agent_val = agent_args.get(key)
        try:
            if abs(float(agent_val) - float(ref_val)) > 1e-2: return False, f"value mismatch for '{key}': expected '{ref_val}', got '{agent_val}'"
        except (ValueError, TypeError):
            if str(agent_val).lower() != str(ref_val).lower(): return False, f"value mismatch for '{key}': expected '{ref_val}', got '{agent_val}'"
    return True, ""

def _exact_match(agent_wf: List[Dict], ref_wf: List[Dict]) -> bool:
    if len(agent_wf) != len(ref_wf): return False
    ref_feeder = next((s.get("arguments", {}).get("feeder") for s in ref_wf if s.get("name") == "load_network"), None)
    for agent_step, ref_step in zip(agent_wf, ref_wf):
        if agent_step.get("name") != ref_step.get("name") or not _args_equal(agent_step.get("arguments",{}), ref_step.get("arguments",{}), agent_step.get("name"), ref_feeder)[0]:
            return False
    return True

def _analyze_workflow(agent_wf: List[Dict], ref_wf: List[Dict]) -> Tuple[bool, str]:
    if not ref_wf:
        if harmful_extras := [s for s in agent_wf if s.get("name") in STATE_CHANGING_TOOLS]:
            names = ','.join(sorted([f"`{s.get('name')}`" for s in harmful_extras]))
            return False, f"harmful_extra_call({names})"
        return True, ""
    ref_feeder = next((s.get("arguments", {}).get("feeder") for s in ref_wf if s.get("name") == "load_network"), None)
    unmatched_ref, unmatched_agent = list(ref_wf), list(agent_wf)
    i = 0
    while i < len(unmatched_agent):
        is_match = False
        for j, ref_step in enumerate(unmatched_ref):
            if unmatched_agent[i].get("name") == ref_step.get("name") and _args_equal(unmatched_agent[i].get("arguments",{}), ref_step.get("arguments",{}), unmatched_agent[i].get("name"), ref_feeder)[0]:
                unmatched_ref.pop(j); unmatched_agent.pop(i)
                is_match = True; break
        if not is_match: i += 1
    if unmatched_ref:
        names = ','.join(sorted([f"`{s.get('name')}`" for s in unmatched_ref]))
        return False, f"missing_tool({names})"
    if harmful_extras := [s for s in unmatched_agent if s.get("name") in STATE_CHANGING_TOOLS]:
        names = ','.join(sorted([f"`{s.get('name')}`" for s in harmful_extras]))
        return False, f"harmful_extra_call({names})"
    return True, ""

def process_and_evaluate_logs(log_dirs: List[Path], gts_file: Path, save_dir: Path, export_json: bool = False):
    print("--- Starting Direct Parsing & Evaluation ---")
    if not gts_file.exists(): sys.exit(f"Error: Ground truth file not found: {gts_file}")
    all_log_files = [f for d in log_dirs if d.exists() for f in d.glob("**/*.log")]
    if not all_log_files: print("No .log files found to process."); return

    gts_data = json.loads(gts_file.read_text(encoding="utf-8"))
    all_gts = {str(item.get("prompt_id", item.get("id"))): item for item in gts_data} if isinstance(gts_data, list) else gts_data
    results_data = []
    
    for log_path in all_log_files:
        try:
            rel_parts = log_path.relative_to(next(d for d in log_dirs if d in log_path.parents)).parts
            mode, model_slug, prompt_id = rel_parts[0], rel_parts[1], rel_parts[2]
            cycle = log_path.stem.replace("run_", "")
            run_identifier = f"{mode}-{model_slug}-{prompt_id}-r{cycle}"
            parsed_data = _parse_single_log(log_path.read_text(encoding="utf-8"))

            if export_json:
                report_dir = save_dir / "intermediate_json_logs" / mode / model_slug / prompt_id
                report_dir.mkdir(parents=True, exist_ok=True)
                (report_dir / f"run_{cycle}.json").write_text(json.dumps({"id": run_identifier, **parsed_data}, indent=2, ensure_ascii=False), encoding="utf-8")
            
            if not (ref_data := all_gts.get(prompt_id)): continue
            agent_wf = parsed_data.get("workflow", [])
            ref_wf = ref_data if isinstance(ref_data, list) else ref_data.get("workflow", [])
            success, reason = _analyze_workflow(agent_wf, ref_wf)
            client, model = model_slug.split('-', 1) if '-' in model_slug else (model_slug, "unknown")
            results_data.append({'id': run_identifier, 'prompt_id': prompt_id, 'mode': mode, 'client': client, 'model': model, 'success': 1 if success else 0, 'precision': 1 if _exact_match(agent_wf, ref_wf) else 0, 'failure_reason': reason, 'ref_tool_calls': len(ref_wf), 'agent_workflow': _format_workflow_to_string(agent_wf), **parsed_data.get("metrics", {})})
        except Exception as e: print(f"Failed to process/evaluate {log_path}. Error: {e}")

    if not results_data: print("No results generated."); return
    save_dir.mkdir(parents=True, exist_ok=True)
    per_run_path = save_dir / "per_run_results.csv"
    fieldnames = ['id', 'mode', 'client', 'model', 'prompt_id', 'success', 'precision', 'prompt_tokens', 'completion_tokens', 'cached_tokens', 'llm_duration_sec', 'tool_calls', 'ref_tool_calls', 'failure_reason', 'agent_workflow']
    with open(per_run_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader(); writer.writerows(sorted(results_data, key=lambda x: x.get('id', '')))
    print(f"--- Direct Evaluation Complete. Results saved to: {per_run_path} ---")

# --- LaTeX and Reporting Logic ---
def _pass_at_k(n: int, c: int, k: int) -> float | None:
    if n < k: return None
    if n == 0 or c < 0 or k < 1 or n < c: return 0.0
    if n - c < k: return 1.0
    try: return 1.0 - (math.comb(n - c, k) / math.comb(n, k))
    except (ValueError, ZeroDivisionError): return 1.0

def _get_pretty_mode_name(mode: str) -> str:
    if mode in MODE_NAMES: return MODE_NAMES[mode]
    if mode.startswith("m4_k"): return f"\\PCO$_{{{mode.split('m4_k')[1]}}}$"
    return mode.replace('_', '\\_')

def _build_tex_table(df: pd.DataFrame, caption: str, modes: list) -> str:
    data = defaultdict(dict)
    for _, r in df.iterrows(): data[f"{r.client}:{r.model.strip()}"][r["mode"]] = r.to_dict()
    colspec = "l|" + "|".join(["ccc"] * len(modes))
    header_modes = " & ".join([f"\\multicolumn{{3}}{{c{'|' if i<len(modes)-1 else ''}}}{{\\textbf{{{_get_pretty_mode_name(m)}}}}}" for i, m in enumerate(modes)])
    header_metrics_row = " & ".join(HEADER_METRICS * len(modes))
    body_rows = []
    for key in sorted(data.keys()):
        _, model = key.split(":", 1)
        cells = [f"{v:.2f}" if pd.notna(v) else "--" for m in modes for v in [data[key].get(m, {}).get(f) for f in ["pass@1", "pass@5", "precision_rate"]]]
        body_rows.append(f"{MODEL_NAME_MAP.get(model, model)} & {' & '.join(cells)} \\\\")
    return f"""\\begin{{table}}[H]\\centering\\footnotesize\\setlength{{\\tabcolsep}}{{4pt}}\\renewcommand{{\\arraystretch}}{{1.05}}{caption}\\resizebox{{\\linewidth}}{{!}}{{\\begin{{tabular}}{{@{{}}{colspec}@{{}}}}\\toprule\\multirow{{2}}{{*}}{{\\textbf{{Model}}}} & {header_modes} \\\\\\cmidrule{{2-{len(modes) * 3 + 1}}} & {header_metrics_row} \\\\\\midrule\n""" + "\n".join(body_rows) + """\n\\bottomrule\\end{tabular}}\n\\end{table}"""

def _load_prompt_texts(file_path: Path) -> Dict[int, str]:
    if not file_path.exists(): return {}
    prompts = {}
    for line in file_path.read_text(encoding="utf-8").splitlines():
        if ":" in line:
            try: prompts[int(pid := line.split(":", 1)[0])] = line.split(":", 1)[1].strip().strip(',"\'')
            except ValueError: continue
    return prompts

def generate_latex(input_csv: Path, output_tex: Path, prompts_file: Path, models: List[str] | None = None):
    print("--- Starting LaTeX Generation ---")
    if not input_csv.exists(): sys.exit(f"Input file not found: {input_csv}")
    
    PROMPT_TEXTS = _load_prompt_texts(prompts_file)
    df = pd.read_csv(input_csv)
    if models: df = df[df['model'].str.strip().isin(models)]
    if df.empty: sys.exit("No data for specified models in the CSV.")

    df['prompt_id'] = pd.to_numeric(df['prompt_id'], errors='coerce')
    df.dropna(subset=['prompt_id'], inplace=True); df['prompt_id'] = df['prompt_id'].astype(int)
    agg = df.groupby(['prompt_id', 'mode', 'client', 'model']).agg(s=('success', 'sum'), r=('success', 'count'), p=('precision', 'sum')).reset_index()
    agg = agg.assign(precision_rate=agg['p'] / agg['r'], **{'pass@1': agg.apply(lambda x: _pass_at_k(x['r'], x['s'], 1), axis=1)}, **{'pass@5': agg.apply(lambda x: _pass_at_k(x['r'], x['s'], 5), axis=1)})
    
    modes = sorted(agg['mode'].unique(), key=lambda m: PREFERRED_MODE_ORDER.index(m) if m in PREFERRED_MODE_ORDER else 99)
    all_tables = []
    
    for pid, prompt_data in sorted(list(agg.groupby('prompt_id'))):
        prompt_txt = PROMPT_TEXTS.get(pid, f"Prompt {pid}").replace('%', '\\%')
        all_tables.append(_build_tex_table(prompt_data, f"\\caption{{$q_{{{pid}}}$: \\textit{{{prompt_txt}}}}}", modes))

    # --- Overall Aggregation Logic ---
    print("\n--- Running Standard Overall Average Summary ---")
    overall_agg = agg.groupby(['mode', 'client', 'model']).agg({'pass@1': 'mean', 'pass@5': 'mean', 'precision_rate': 'mean'}).reset_index()

    if not overall_agg.empty:
        print("\n--- Overall Average Results ---")
        for mode in modes:
            print(f"\n--- Mode: {mode} ---")
            mode_data = overall_agg[overall_agg['mode'] == mode].set_index('model')
            print(mode_data[['pass@1', 'pass@5', 'precision_rate']].to_string(float_format="%.2f"))
        print("\n" + "-"*30 + "\n")
        all_tables.append(_build_tex_table(overall_agg, "\\caption{Average over all prompts.}", modes))

    output_tex.parent.mkdir(parents=True, exist_ok=True)
    output_tex.write_text("\n\n".join(all_tables), encoding="utf-8")
    print(f"--- LaTeX Generation Complete. Output saved to: {output_tex} ---")

if __name__ == "__main__":
    # --- Core Configuration ---
    BASE_DIR = Path(__file__).resolve().parent.parent
    LOGS_TO_PROCESS = [BASE_DIR / "logs_0.7_temp"]  # Configure the log folder to process
    PROMPTS_FILE = BASE_DIR / "30_queries.txt"
    
    # --- Evaluation Flags ---
    RUN_EVALUATION = True
    RUN_GENERATE_LATEX = True
    EXPORT_INTERMEDIATE_JSON = False
    MODELS_TO_INCLUDE = None  # Example: ["gpt-4o"] or None for all

    # --- Path Setup ---
    gts_file = BASE_DIR / "ground_truth" / "ground_truth_workflow" / "merged.json"
    log_folder_name = LOGS_TO_PROCESS[0].name if LOGS_TO_PROCESS else "default"
    output_dir = BASE_DIR / "evaluation_output" / f"output_{log_folder_name}"
    
    # --- Pipeline Execution ---
    print("--- Running Analysis Pipeline ---")
    eval_csv_path = output_dir / "per_run_results.csv"
    latex_output_path = output_dir / "all_prompt_results.tex"

    if RUN_EVALUATION: 
        process_and_evaluate_logs(
            log_dirs=LOGS_TO_PROCESS, 
            gts_file=gts_file, 
            save_dir=output_dir, 
            export_json=EXPORT_INTERMEDIATE_JSON
        )

    if RUN_GENERATE_LATEX:
        if eval_csv_path.exists():
            generate_latex(
                input_csv=eval_csv_path, 
                output_tex=latex_output_path, 
                prompts_file=PROMPTS_FILE, 
                models=MODELS_TO_INCLUDE
            )
        else:
            print(f"\n[ERROR] CSV not found, cannot generate LaTeX: {eval_csv_path}")

    print("\n--- Pipeline execution finished. ---")
