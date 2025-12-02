import os
import json
import ast
from pathlib import Path

def parse_node_value(node):
    """
    Recursively parses an AST node to extract its Python literal value,
    making it suitable for JSON serialization. It also replaces specific
    hardcoded values with placeholders.
    """
    # This map defines which hardcoded values get replaced by placeholders.
    reverse_replacements = {
        "south_hero": "{location}",
        "2025-03-19 20:00:00": "{YYYY-MM-DD} {HH:MM}",
        "2025-03-19 20:00": "{YYYY-MM-DD} {HH:MM}",
        44.64: "{latitude}",
        -73.30: "{longitude}"
    }

    if isinstance(node, ast.Constant):
        value = node.value
        # Check if the constant's value should be replaced.
        return reverse_replacements.get(value, value)
    elif isinstance(node, ast.Name):
        return node.id
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        # This handles negative numbers like the longitude.
        operand_value = parse_node_value(node.operand)
        if isinstance(operand_value, (int, float)):
            value = -operand_value
            return reverse_replacements.get(value, value)
        # Fallback for complex unary operations
        return f"<{ast.unparse(node)}>"
    elif isinstance(node, ast.List):
        return [parse_node_value(el) for el in node.elts]
    elif isinstance(node, ast.Dict):
        return {parse_node_value(k): parse_node_value(v) for k, v in zip(node.keys, node.values)}
    else:
        # Fallback for any other unsupported node types
        return f"<{ast.unparse(node)}>"

def process_file(file_path, output_dir, query_map):
    """
    Parses a single Python file, extracts its workflow, and saves the corresponding JSON file.
    """
    file_name = file_path.name
    print(f"Processing {file_name}...")

    try:
        file_id_str = file_path.stem
        file_id = int(file_id_str)
    except (ValueError, IndexError):
        print(f"  Skipping {file_name}: Filename must be a number (e.g., '1.py').")
        return

    query = query_map.get(file_id)
    if not query:
        print(f"  Skipping {file_name}: No query found for ID '{file_id}'.")
        return

    # The placeholder replacement block has been removed to keep placeholders in the query.

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
    except Exception as e:
        print(f"  Error parsing AST for {file_name}: {e}")
        return

    workflow = []

    class CallVisitor(ast.NodeVisitor):
        """A dedicated AST visitor to find and record workflow steps."""
        def visit_Call(self, node):
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                if node.func.value.id in ["loader", "analyzer", "simulator"]:
                    function_name = node.func.attr
                    # `parse_node_value` will now handle the reverse replacement.
                    arguments = {kw.arg: parse_node_value(kw.value) for kw in node.keywords}
                    workflow.append({"name": function_name, "arguments": arguments})
            self.generic_visit(node)

    CallVisitor().visit(tree)

    # Assemble the final JSON structure without unnecessary fields
    data = {
        "id": f"{file_id:03d}",
        "query": query,
        "workflow": workflow
    }

    try:
        output_filename = f"{file_id:03d}.json"
        output_path = output_dir / output_filename
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        print(f"  Successfully created {output_filename}")
    except Exception as e:
        print(f"  Error writing JSON for {file_name}: {e}")

def merge_json_files(directory="example/example_workflow", output_file="example/example_workflow/merged.json"):
    """
    Merges all numbered JSON files in a directory into a single file.
    """
    print("\nMerging all generated JSON files...")
    json_files = [
        f for f in os.listdir(directory)
        if f.endswith(".json") and f.split(".")[0].isdigit()
    ]
    json_files.sort(key=lambda x: int(x.split(".")[0]))

    merged_data = []
    for fname in json_files:
        filepath = os.path.join(directory, fname)
        with open(filepath, "r") as infile:
            data = json.load(infile)
            merged_data.append(data)

    with open(output_file, "w") as outfile:
        json.dump(merged_data, outfile, indent=2)
    print(f"Successfully merged {len(json_files)} files into {output_file}")

def main():
    """
    Main function to set up directories, define queries, and process all script files.
    """
    main_dir = Path("example/example_main")
    output_dir = Path("example/example_workflow")
    output_dir.mkdir(exist_ok=True)

    if not main_dir.is_dir():
        print(f"Error: Directory '{main_dir}' not found. Please create it and place your Python scripts inside.")
        return

    # A direct mapping of script IDs to their corresponding natural language queries.
    query_map = {
        1: "Load the {location} feeder model and report counts of buses, lines, and transformers as a quick integrity check.",
        2: "At {YYYY-MM-DD} {HH:MM}, compute the total real/reactive demand and the total available solar for the {location} feeder, then report the net demand.",
        3: "Load {location} feeder data and print a sample of the first 12 bus voltages (magnitude and angle) without running any simulation.",
        4: "Without running any solver, export the per-phase bus voltages (real/imag) from the input data of the {location} feeder to a JSON file, and print the first 10 entries.",
        5: "On {location} at {YYYY-MM-DD} {HH:MM}, run an L1 current-infeasibility analysis with voltage bounds 0.93-1.07 p.u. for all buses except IDs [4, 19, 42] which must be within 0.98-1.02 p.u.; also enforce a 110% transformer loading limit. Plot the infeasible-current map and export bus voltages to CSV.",
        6: "Run a smooth L2 DHC on {location} at {YYYY-MM-DD} {HH:MM}, enforcing 112% cable headroom and 105% transformer headroom. Use IPOPT with tolerance 5e-5 and 75 iterations. After solving, plot the voltage topology map and list the top 10 buses by curtailed power.",
        7: "Execute an L-infinity DHC analysis on the {location} feeder for {YYYY-MM-DD} {HH:MM}. Enforce a transformer loading limit of 110% of the rated value. After the analysis, generate a plot showing the resulting bus voltage magnitudes across the network.",
        8: "Without any analysis, load the {location} feeder and export a list of all unique bus names to a JSON file.",
        9: "Run an L1 current-infeasibility analysis on the {location} feeder at {YYYY-MM-DD} {HH:MM} using the default solver and setting the solver tolerance of 1e-3, then list the top 8 buses by infeasible current and plot the results.",
        10: "For the {location} feeder at {YYYY-MM-DD} {HH:MM}, run L2 current-infeasibility with transformer limits at 110%, applying global voltage bounds of 0.90-1.10 p.u. and custom bounds of 0.95-1.05 p.u. for 5th, 10th and 30th bus using id. Then plot both the bus voltages and infeasible currents."
    }


    excluded_files = {"generate_gts.py", "merged.py", "merge.py", "run.py"}

    files_to_process = [
        p for p in main_dir.glob("*.py")
        if p.name not in excluded_files and p.stem.isdigit()
    ]

    for file_path in sorted(files_to_process, key=lambda p: int(p.stem)):
        process_file(file_path, output_dir, query_map)
    
    merge_json_files(directory=str(output_dir), output_file=str(output_dir / "merged.json"))

if __name__ == "__main__":
    main()

