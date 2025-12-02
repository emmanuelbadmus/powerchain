import os
import re
import json
import ast
import shutil  # Import the shutil module for directory operations
from pathlib import Path

# --- Configuration ---
# --- UPDATED: Changed .parent to .parent.parent to point to the project root ---
BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE_DIR / "output" / "agent_runs"

# --- UPDATED: List all the log directories you want to process ---
LOG_DIRECTORIES = [
    
    # BASE_DIR /  "output" /"logs_o_no_noise",
    # BASE_DIR / "output" / "logs_no_noise",
    # BASE_DIR / "logs_qwen_no_noise",
    
    
    # BASE_DIR / "logs_qwen3",
    # BASE_DIR / "logs_qwen2.5",
    # BASE_DIR / "output" / "logs_with_extra_noise_tools_and_workflows",
    # BASE_DIR / "output" / "logs_o_series",

    
    BASE_DIR / "output" / "logs_k_series",
    BASE_DIR / "output" / "logs_o_k_full",

    # BASE_DIR / "output" / "logs_with_noise_workflow",
]

# --- Regex Constants for Log Parsing ---
TOOL_CALL_PAT = re.compile(r"\[single_agent\]\s+Calling tool:\s+([A-Za-z0-9_]+)\((.*?)\)", re.DOTALL)
LLM_STATS_PAT = re.compile(r"Input Tokens:\s*(?P<input>[\d,]+)\s*(?:\|\s*Cached Tokens:\s*(?P<cached>[\d,]+)\s*)?\|\s*Output Tokens:\s*(?P<output>[\d,]+).*?\bTime Elapsed:\s*(?P<elapsed>[0-9.]+)", re.DOTALL)
QUERY_PAT = re.compile(r"Query:\s*(.*?)\n", re.DOTALL)


def parse_log_file(log_content: str) -> dict:
    """
    Parses the raw log content to extract the workflow and flattened metrics.
    """
    
    executed_workflow = []
    for match in TOOL_CALL_PAT.finditer(log_content):
        name, args_str = match.groups()
        args = {}
        if args_str and args_str.strip():
            try:
                # First attempt: treat as a valid JSON string
                args = json.loads(args_str)
            except json.JSONDecodeError:
                try:
                    # Second attempt: treat as a Python literal (e.g., dict, tuple)
                    args = ast.literal_eval(args_str)
                except (ValueError, SyntaxError):
                    # Fallback: store the raw string if parsing fails
                    args = {"raw_args": args_str}
        
        executed_workflow.append({"name": name, "arguments": args})

    llm_messages = []
    for m in LLM_STATS_PAT.finditer(log_content):
        llm_messages.append({
            "prompt_tokens": int(m.group("input").replace(",", "")),
            "completion_tokens": int(m.group("output").replace(",", "")),
            "cached_tokens": int(m.group("cached").replace(",", "")) if m.group("cached") else 0,
            "time_elapsed": float(m.group("elapsed"))
        })
        
    metrics = {
        "prompt_tokens": sum(m.get("prompt_tokens", 0) for m in llm_messages), 
        "completion_tokens": sum(m.get("completion_tokens", 0) for m in llm_messages), 
        "cached_tokens": sum(m.get("cached_tokens", 0) for m in llm_messages), 
        "llm_duration_sec": sum(m.get("time_elapsed", 0.0) for m in llm_messages),
        "tool_calls": len(executed_workflow)
    }
    
    return {"workflow": executed_workflow, "metrics": metrics}


def find_query_in_log(log_content: str) -> str:
    """Extracts the original user query from the log content."""
    query_match = QUERY_PAT.search(log_content)
    if query_match:
        return query_match.group(1).strip().replace('"', '')
    return "Query not found in log"


def process_logs():
    """
    Walks through all configured log directories, parses each log file,
    and generates a structured JSON report in a mirrored directory structure.
    """
    print("--- Starting report generation from logs ---")
    
    # --- NEW: Clear the output directory before generating new reports ---
    if REPORT_DIR.exists():
        print(f"Clearing existing report directory: {REPORT_DIR}")
        shutil.rmtree(REPORT_DIR)
    
    # --- Create the main reports directory ---
    print(f"Creating fresh report directory at: {REPORT_DIR}")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # --- UPDATED: Collect all log files from all specified directories first ---
    all_log_files = []
    for log_dir in LOG_DIRECTORIES:
        if log_dir.exists():
            print(f"Scanning for .log files in: {log_dir}")
            all_log_files.extend(log_dir.glob("**/*.log"))
        else:
            print(f"Warning: Log directory not found, skipping: {log_dir}")
    
    if not all_log_files:
        print("No .log files found in any of the specified directories. Nothing to process.")
        return

    processed_count = 0
    for log_path in all_log_files:
        try:
            # Determine the base log directory for this file to correctly get relative path
            base_log_dir = next(d for d in LOG_DIRECTORIES if d in log_path.parents)
            
            # Extract metadata from the file path
            parts = log_path.relative_to(base_log_dir).parts
            mode, model_slug, prompt_id = parts[0], parts[1], parts[2]
            cycle = log_path.stem.replace("run_", "")
            
            run_identifier = f"{mode}-{model_slug}-{prompt_id}-r{cycle}"

            with open(log_path, "r", encoding="utf-8") as f:
                log_content = f.read()
            
            parsed_data = parse_log_file(log_content)
            query = find_query_in_log(log_content)
            
            client, model = model_slug.split('-', 1) if '-' in model_slug else (model_slug, "unknown")

            result_payload = {
                "id": run_identifier,
                "query": query,
                "workflow": parsed_data.get("workflow", []),
                "metrics": {
                    "client": client, 
                    "model": model, 
                    "mode": mode,
                    **parsed_data.get("metrics", {})
                }
            }
            
            # The rest of the logic works perfectly to mirror the structure
            report_dir = REPORT_DIR / mode / model_slug / prompt_id
            report_dir.mkdir(parents=True, exist_ok=True)
            report_path = report_dir / f"run_{cycle}.json"
            
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(result_payload, f, indent=2, ensure_ascii=False)
            
            processed_count += 1

        except Exception as e:
            print(f"Failed to process log file {log_path}. Error: {e}")

    print(f"\n--- Report generation complete. Processed {processed_count} of {len(all_log_files)} log files. ---")
    print(f"JSON reports saved in: {REPORT_DIR}")


if __name__ == "__main__":
    process_logs()
