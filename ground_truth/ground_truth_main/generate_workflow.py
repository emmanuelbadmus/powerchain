import os
import json
import ast
from pathlib import Path
from typing import Dict, Any

def parse_node_value(node: ast.expr) -> Any:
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
        # Fallback for complex unary operations
        return f"<{ast.unparse(node)}>"
    elif isinstance(node, ast.List):
        return [parse_node_value(el) for el in node.elts]
    elif isinstance(node, ast.Dict):
        return {parse_node_value(k): parse_node_value(v) for k, v in zip(node.keys, node.values)}
    else:
        # Fallback for any other unsupported node types
        try:
            return ast.unparse(node)
        except AttributeError:
            return "<Unsupported AST Node>"

def process_file(file_path: Path, output_dir: Path, query_map: Dict[int, str]):
    """
    Parses a single Python file, extracts its workflow, and saves the corresponding JSON file.
    """
    file_name = file_path.name
    print(f"Processing {file_name}...")

    try:
        file_id = int(file_path.stem)
    except ValueError:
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
        """A dedicated AST visitor to find and record workflow steps."""
        def visit_Call(self, node):
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                if node.func.value.id in ["loader", "analyzer", "simulator"]:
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

def merge_json_files(directory: Path, output_filename: str = "merged.json"):
    """
    Merges all numbered JSON files in a directory into a single file.
    """
    print(f"\nMerging all generated JSON files in {directory}...")
    
    json_files = [
        f for f in directory.iterdir()
        if f.is_file() and f.suffix == ".json" and f.stem.isdigit()
    ]
    json_files.sort(key=lambda x: int(x.stem))

    merged_data = []
    for filepath in json_files:
        with open(filepath, "r", encoding='utf-8') as infile:
            try:
                data = json.load(infile)
                merged_data.append(data)
            except json.JSONDecodeError as e:
                print(f"  Warning: Skipping invalid JSON file {filepath.name}: {e}")

    output_path = directory / output_filename
    with open(output_path, "w", encoding='utf-8') as outfile:
        json.dump(merged_data, outfile, indent=2)
    print(f"Successfully merged {len(json_files)} files into {output_path}")

def main():
    """
    Main function to dynamically set up directories, define queries, and process all script files.
    """
    # --- Dynamic Path Configuration ---
    # The script determines its own location to figure out where to read from and write to.
    # It assumes a structure like:
    # /any_parent_folder
    #   ├── ..._main/       (contains this script and the .py files to process)
    #   └── ..._workflow/   (where the output .json files will be saved)
    
    # This is the directory containing this script (e.g., /path/to/ground_truth_main)
    main_dir = Path(__file__).parent.resolve()
    
    # This is the parent directory (e.g., /path/to/)
    parent_dir = main_dir.parent
    
    # Check for expected directory naming convention
    if not main_dir.name.endswith("_main"):
        print(f"Error: Script directory '{main_dir.name}' must end with '_main' for automatic path configuration.")
        return
        
    # Create the corresponding workflow directory name (e.g., ground_truth_workflow)
    workflow_dir_name = main_dir.name.replace("_main", "_workflow")
    
    # This is the directory where JSON files will be created (e.g., /path/to/ground_truth_workflow)
    output_dir = parent_dir / workflow_dir_name
    output_dir.mkdir(exist_ok=True)
    
    print(f"Input directory: {main_dir}")
    print(f"Output directory: {output_dir}\n")

    # A direct mapping of script IDs to their corresponding natural language queries.
    query_map = {
        1: "How many capacitors are in the Rochester feeder, Vermont?",
        2: "How many transformers are present in the Stowe feeder?",
        3: "How many regulators are there in the Glover feeder?",
        4: "How many total buses exist in the South Hero feeder?",
        5: "What is the total real and reactive load on the Rochester feeder at 02:00 on March 20, 2025?",
        6: "What is the solar generation output on the Stowe electric feeder at 5 pm on March 17, 2025?",
        7: "What is the total real power on the Glover feeder at 6 pm, March 22nd, 2025?",
        8: "Export all the nodes' names in the Rochester feeder into a txt file?",
        9: "Export all nodes whose nominal voltage is less than 240 volts in the Stowe feeder into a CSV file.",
        10: "Can you export all nodes whose voltage is 120 volts in the South Hero feeder into a txt file?",
        11: "Without running any analysis, plot the bus voltage magnitudes from the input data for the Glover distribution network at 11:00 AM, 18th of March, 2025.",
        12: "Run steady-state three-phase power flow on the Stowe DN representing the 2025-03-21 09:00 local time conditions, then plot the bus voltage magnitudes.",
        13: "Run power flow on Vermont’s Rochester feeder at 22:00, 19 March 2025, with a tolerance of 1e-3 and a maximum of 100 iterations. Export the bus voltage results to a CSV file.",
        14: "Perform an analysis for the South Hero network representing 7 PM on March 17, 2025: first run steady-state power flow, use historical solar irradiance and AMI data from that time, then list the voltage magnitude and angle from the result of the first 20 buses.",
        15: "Run dynamic hosting capacity on the Stowe feeder in Vermont at 3 PM on March 20, 2025. Choose the option that outputs sparse curtailment. For the analysis, use IPOPT solver with a tolerance of 1e-4. Plot the curtailed power and list the top 7 curtailed buses from the results.",
        16: "Run dynamic hosting capacity on the Rochester DN at 01:00 hours on 23 Mar 2025. Use the fair curtailment approach that minimizes the maximum curtailment at any bus. Plot the resulting voltage profile.",
        17: "Run L2 dynamic hosting capacity. Use the Glover network. The time and date representing the network condition is noon on the 16th of March, 2025. Set the maximum solver iteration count to 100 and the tolerance to 1e-2. After analysis, export the voltages into a CSV file.",
        18: "Run a sparse current infeasibility analysis for the South Hero system in Vermont, representing 10 AM, 22nd of March, 2025 conditions. Do not consider voltage, current, and transformer limits. List all the buses with voltage outside 5 percent of the nominal value.",
        19: "Run L2 current infeasibility analysis for the Rochester network at 8:00 PM on March 18, 2025. Use IPOPT as the solver. Set the solver max iteration to 500. Afterwards, plot the infeasible current results.",
        20: "For the Glover network at 6:00 PM on March 21, 2025, run L1 current infeasibility analysis. Set the convergence tolerance to 1e-6. Report the top 5 buses with the highest infeasible currents. Then, plot the voltage magnitude after this analysis.",
        21: "Load the Rochester feeder for 2025-03-19 15:00 and run dynamic hosting capacity with sparse (L1) curtailment using solar irradiance for that time. Enforce 0.95–1.05 p.u. voltage at all nodes and limit transformer loading to 110% of rating. After solving, plot the curtailed power using the default feeder topology map (edges by connectivity, buses color-coded by curtailment).",
        22: "Run dynamic hosting capacity on the Glover distribution network at 11:00 AM on March 17, 2025. Use a fair curtailment strategy. Enforce transformer loading and cable current to be within 107% of the rated value. Solve the model with IPOPT with a maximum of 200 iterations and a convergence tolerance 1e-6. After solving the problem, plot the resulting bus voltage profile with the voltage values and the coordinates.",
        23: "Run dynamic hosting capacity on the Stowe network at 22:00 on 2025-03-20 with an L2 curtailment strategy, using solar irradiance and AMI data from that date. Enforce bus voltages between 0.94 and 1.06 p.u. and line current up to 110% of rating. Then plot bus voltages using the default feeder topology map (edges by connectivity, buses color-coded by voltage magnitude).",
        24: "Run a norm 2 dynamic hosting capacity study on the South Hero feeder scheduled for 2025-03-21 at 08:00. Use solar irradiance data for that time. Ensure cable currents do not exceed 112 percent of their rating. After analysis, do a sanity check to highlight whether any buses operate outside normal limits.",
        25: "Perform L2 current infeasibility analysis on the Rochester feeder in Vermont at 18:00 on 2025-03-18. Use solar data from the exact date and time. Enforce bus voltage magnitudes within 0.94–1.06 p.u. for all buses except for load bus ids [1, 25, 67]. Constrain these buses to a tighter voltage tolerance between 0.97 and 1.03 p.u. Apply transformer loading limits of 107%. Use the IPOPT solver with a tolerance of 1e-6 and a maximum of 300 iterations. Report the top five buses with the highest infeasible currents. Then, both the updated voltage profile plot and the infeasible current plot will be generated.",
        26: "Run a sparse current infeasibility analysis on the Stowe feeder for March 22, 2025, at 16:00. Allow transformer loading limits up to 115% of the rated value. Solve using IPOPT, setting a tolerance of 1e-5 and maximum iterations to 1000. After the analysis, list the top 10 buses with the highest infeasible currents and export the voltage to a CSV file.",
        27: "Perform a fair dynamic hosting capacity analysis on the Glover network for noon on March 20, 2025. Impose a global voltage constraint of 0.96 to 1.04 p.u. to all nodes. Enforce a cable ampacity limit of 115 percent of the nominal rating. Solve the model using the IPOPT solver with a maximum of 300 iterations and a convergence tolerance of 1e-4. After solving the problem, generate a plot with the curtailed power values and the coordinates. Lastly, list the top 10 buses with the highest curtailment.",
        28: "Analyze the South Hero feeder at 09:00 on March 17, 2025. Run a constrained power flow analysis, ensuring that all transformer loading does not exceed 90% of its rating and the line limit is not more than the rated value. Use the IPOPT solver with a tolerance of 1e-4 and a maximum of 200 iterations. After the simulation, report whether the solving process was successful, and then generate the plot.",
        29: "For the Rochester network at 20:00 on March 19, 2025, run a L2 norm dynamic hosting capacity analysis while enforcing a cable current limit of 110% of its rating, a transformer loading limit of 115% of its rating, and bus voltage magnitudes between 0.96 and 1.04 p.u. Use the IPOPT solver with a convergence tolerance of 1e-6 and maximum iterations of 250. After the analysis is completed, plot the curtailed power distribution across the network. Then list the top 5 buses with the highest curtailment. Finally, export all the bus voltages (real and imaginary components) to a CSV file with their bus ID.",
        30: "Conduct a L2 norm current infeasibility study for the Stowe feeder, representing conditions at 10:00 on March 23, 2025. In this analysis, a global voltage of 0.94–1.06 p.u. is applied to all the buses except buses with IDs of 10, 25, and 36. These buses' voltage should be between 0.98 and 1.02 pu. Additionally, enforce a global transformer loading limit of 115% of its rating. Solve the model using IPOPT, with a tolerance of 1e-6 and a maximum iteration count of 1000. After solving the problem, generate a plot visualizing the infeasible currents of each bus on a map, and another plot showing the bus voltage on a map."
    }

    # Dynamically exclude the current script from being processed
    excluded_files = {"generate_gts.py", "merged.py", "merge.py", "run.py", Path(__file__).name}

    files_to_process = [
        p for p in main_dir.glob("*.py")
        if p.name not in excluded_files and p.stem.isdigit()
    ]

    for file_path in sorted(files_to_process, key=lambda p: int(p.stem)):
        process_file(file_path, output_dir, query_map)
    
    # Call the merge function with the dynamically determined output directory
    merge_json_files(directory=output_dir)

if __name__ == "__main__":
    main()
