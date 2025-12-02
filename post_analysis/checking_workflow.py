import re
import json
from pathlib import Path
from collections import defaultdict

def load_ground_truth_queries(filepath):
    """Loads a JSON file and returns a list of all 'query' values, normalized."""
    queries = []
    try:
        with open(filepath, "r") as f:
            data = json.load(f)
        for item in data:
            if "query" in item:
                queries.append(item["query"].strip().lower())
    except FileNotFoundError:
        print(f"Error: Ground truth file not found at {filepath}")
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from {filepath}")
    return queries

def print_transposed_table(results):
    """Prints the collected results in a transposed, compact table."""
    if not results:
        print("No results to display.")
        return

    print("--- Aggregated Results ---")

    # 1. Discover all models, query IDs, and runs from the collected data
    all_models = sorted(results.keys())
    all_query_ids = sorted(
        list(set(qid for model_res in results.values() for qid in model_res.keys())),
        key=lambda x: int(x)
    )
    
    # Assume all models have the same runs; get them from the first entry
    first_model_runs = results.get(all_models[0], {})
    first_query_runs = first_model_runs.get(all_query_ids[0], {})
    all_run_names = sorted(first_query_runs.keys())

    # 2. Calculate column widths for clean alignment
    query_id_width = len("Query ID")
    model_col_widths = {}
    for model in all_models:
        # A typical result string is "2, 2, 2, 2, 2"
        example_result_str = ", ".join(["-"] * len(all_run_names))
        # Column width is the larger of the model name or the result string
        model_col_widths[model] = max(len(model), len(example_result_str))

    # 3. Print the table header
    header = f"{'Query ID'.ljust(query_id_width)} | "
    header += " | ".join([model.center(model_col_widths[model]) for model in all_models])
    print(header)

    # Print the header separator line
    separator_line = f"{'-' * query_id_width}-+-" + "-+-".join(["-" * model_col_widths[model] for model in all_models])
    print(separator_line)

    # 4. Print each data row, one for each query ID
    for qid in all_query_ids:
        row_str = f"{qid.ljust(query_id_width)} | "
        model_results = []
        for model in all_models:
            # Safely get the counts for each run, defaulting to "-" if not found
            counts = [str(results.get(model, {}).get(qid, {}).get(run, "-")) for run in all_run_names]
            counts_str = ", ".join(counts)
            model_results.append(counts_str.center(model_col_widths[model]))
        
        row_str += " | ".join(model_results)
        print(row_str)

def main():
    """
    Main function to iterate through logs, count query occurrences,
    and display the results in a formatted, transposed table.
    """
    ground_truth_file = Path("Input_data/workflow/merged.json")
    logs_dir = Path("output/logs_with_noise_tools_and_workflows/m4")

    gt_queries = load_ground_truth_queries(ground_truth_file)
    if not gt_queries:
        print(f"Aborting: No queries found in '{ground_truth_file}'.")
        return
        
    if not logs_dir.is_dir():
        print(f"Error: Log directory not found at '{logs_dir}'")
        return

    print(f"--- Analyzing all logs in: {logs_dir} ---\n")
    
    log_files = sorted(logs_dir.rglob("*.log"))
    if not log_files:
        print("No .log files found.")
        return

    results = defaultdict(lambda: defaultdict(dict))
    
    for log_path in log_files:
        try:
            parts = log_path.relative_to(logs_dir).parts
            if len(parts) == 3:
                model, query_id, run_name = parts
            else:
                continue

            with open(log_path, "r", encoding='utf-8', errors='ignore') as f:
                log_content = f.read().lower()

            match_count = sum(1 for query in gt_queries if query in log_content)
            results[model][query_id][run_name] = match_count
        except Exception:
            continue

    print_transposed_table(dict(results))
    
    print("\n--- Summary ---")
    print(f"Total log files processed: {len(log_files)}")
    print("---------------")

if __name__ == "__main__":
    main()

