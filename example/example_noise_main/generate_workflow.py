import os
import json
import ast
from pathlib import Path

def parse_node_value(node):
    """
    Recursively parses an AST node to extract its Python literal value,
    making it suitable for JSON serialization.
    """
    if isinstance(node, ast.Constant):
        return node.value
    elif isinstance(node, ast.Name):
        return node.id
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        operand_value = parse_node_value(node.operand)
        if isinstance(operand_value, (int, float)):
            return -operand_value
        return f"<{ast.unparse(node)}>"
    elif isinstance(node, ast.List):
        return [parse_node_value(el) for el in node.elts]
    elif isinstance(node, ast.Dict):
        return {parse_node_value(k): parse_node_value(v) for k, v in zip(node.keys, node.values)}
    else:
        return f"<{ast.unparse(node)}>"

def process_file(file_path, output_dir, query_map):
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

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
    except Exception as e:
        print(f"  Error parsing AST for {file_name}: {e}")
        return

    workflow = []

    class CallVisitor(ast.NodeVisitor):
        def visit_Call(self, node):
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                if node.func.value.id in ["loader", "analyzer", "simulator", "powerflow"]:
                    function_name = node.func.attr
                    arguments = {kw.arg: parse_node_value(kw.value) for kw in node.keywords}
                    workflow.append({"name": function_name, "arguments": arguments})
            self.generic_visit(node)

    CallVisitor().visit(tree)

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

def merge_json_files(directory="example/example_noise_workflow", output_file="example/example_noise_workflow/merged.json"):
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
    main_dir = Path("example/example_noise_main")
    output_dir = Path("example/example_noise_workflow")
    output_dir.mkdir(exist_ok=True)

    if not main_dir.is_dir():
        print(f"Error: Directory '{main_dir}' not found. Please create it and place your Python scripts inside.")
        return

    query_map = {
        1: "Combine user-defined and existing GIS-based PV systems from {gis_file_path} for substation {substation_id}. For {date} between {start_time} and {end_time}, process their weather and POA data, estimate necessary parameters, and calculate the final power output for all systems.",
        2: "Import and load PV data from the GIS file for substation {substation_id}, then confirm the total count and retrieve the feeder and substation identifiers.",
        3: "Load the user-defined PV systems, then import and load the existing systems from GIS file {gis_file_path} for substation {substation_id}, and finally report the total count.",
        4: "From the GIS file at {gis_file_path} for substation {substation_id} and feeder {feeder_id}, import existing PV systems. Then, for the time period {start_time} to {end_time} on {date}, load them, attach weather data, compute POA, and calculate their power output.",
        5: "For the user-defined PV systems on {date} between {start_time} and {end_time}, load them, fetch weather data, and compute the Plane of Array irradiance.",
        6: "Load the user-defined PV model and report the total number of systems found.",
        7: "Load my custom PV systems from the user file and estimate only their electrical diode model parameters.",
        8: "Import PVs from the GIS data at {gis_file_path} for substation {substation_id} feeder {feeder_id}, load them, and calculate the POA irradiance for {date} between {start_time} and {end_time}.",
        9: "For the period from {start_time} to {end_time} on {date}, load the user-defined PV systems, attach weather data, compute the POA, estimate parameters, and then calculate the power flow.",
        10: "For all existing PV systems from the GIS data on feeder {feeder_id}, load them into the model and just attach the appropriate weather data."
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
