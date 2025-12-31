# import os
# os.system('cls' if os.name == 'nt' else 'clear')
# os.environ["TOKENIZERS_PARALLELISM"] = "false"

import argparse
import sys
import re
import io
from pathlib import Path
from contextlib import redirect_stdout

from agent_core.llm_clients.base_client import BaseClient
from agent_core.modules.messages import Messages
from agent_core.teams.single_agent import SingleAgent
from agent_core.workflow_matcher import get_workflow

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(SRC_DIR))

from src.network.shared_registry import SharedRegistry
from src.network.network_loader import NetworkLoader
from src.network.network_analyzer import NetworkAnalyzer
from network.network_simulator import NetworkSimulator
from src.helper_func.geojson_func import check_geojson
from src.pv.pv_loader import PVLoader
from src.pv.pv_powerflow import PVPowerflow
from src.pv.pv_analyzer import PVAnalyzer
from src.network.PQ_from_AMI import AMI
from src.notifications import NotificationSystem
import json
import config



class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for s in self.streams:
            s.write(data)
            s.flush()

    def flush(self):
        for s in self.streams:
            s.flush()

def extract_tool_calls(stdout_log: str):
    """
    Extract proposed and executed tool calls (with arguments).

    Returns:
      proposed: List[List[dict]]  
          Each assistant turn is a list of dicts like {"name": str, "args": dict}
      executed: List[dict]        
          List of executed calls in order, each as {"name": str, "args": dict}
    """
    # === Executed calls ===
    executed_pat = re.compile(
        r"\[single_agent\]\s+Calling tool:\s+([A-Za-z0-9_]+)\((\{.*?\})?\)",
        re.DOTALL
    )
    executed = []
    for match in executed_pat.finditer(stdout_log):
        name, args_str = match.groups()
        try:
            args = json.loads(args_str) if args_str else {}
        except json.JSONDecodeError:
            args = {"raw": args_str}
        executed.append({"name": name, "args": args})

    # === Proposed calls ===
    block_pat = re.compile(r"Tool Calls:\s*\[(.*?)\]", re.DOTALL)
    call_pat = re.compile(
        r"name=([A-Za-z0-9_]+).*?arguments=(\{.*?\})",
        re.DOTALL
    )

    proposed_blocks = []
    for block_match in block_pat.finditer(stdout_log):
        block_text = block_match.group(1)
        calls = []
        for call_match in call_pat.finditer(block_text):
            name, args_str = call_match.groups()
            try:
                args = json.loads(args_str)
            except json.JSONDecodeError:
                args = {"raw": args_str}
            calls.append({"name": name, "args": args})
        if calls:
            proposed_blocks.append(calls)

    return proposed_blocks, executed



# --- main function ---
def main(client="openai", model="gpt-4o-mini", match_mode="local", match_model="intfloat/e5-base-v2"):

    # prompt = "How many capacitors are in the SH feeder, Vermont?"
    # prompt = "What is the total real and reactive load on the South Hero network at 14:00 on 16 March 2025?"
    # prompt = "How much solar generation is available on the South Hero electric feeder at 2:00 p.m. on March 16, 2025?"
    prompt = "Plot the bus voltage magnitudes for the South Hero distribution model before running any simulation."
    # prompt = "plot the bus voltage magnitudes for the South Hero distribution model from existing data for 14:00 on 16 March 2025. 'Existing here refers to the fact that you do not need to run powerflow or other simulations to generate new data. Please use rag_search first.'"    
    # prompt = "Run steady-state three-phase power flow on the South Hero DN at 2025-03-16 14:00 local time, and then plot the bus voltage magnitudes."
    # prompt = "After solving power flow on Vermont’s South Hero feeder at 14:00, 16 March 2025 with a tolerance of 1e-3 and a maximum of 100 iterations, export the complete bus voltage results to a CSV file."
    # prompt = "Perform a historical analysis for 2 PM on March 16, 2025: run steady-state power flow on the South Hero system in Vermont using historical solar irradiance and ami data , and list the voltage magnitude and angle for the first 20 buses."
    # prompt = "Run dynamic hosting capacity with sparse curtailment for the SH feeder in Vermont at 2 PM on March 16, 2025, using the Ipopt solver with a tolerance of 1e-6. Afterwards, plot the curtailed power and list the top 7 curtailed buses."
    # prompt = "load network file for South Hero network in Vermont on 16-03-2025 at 14:00. Run dynamic hosting capacity. Assume solar irradiance data for that date. Choose sparse curtailment strategy. Enforce voltage limit between 0.95 and 1.05 at all voltage node. Limit transformer flow to 110%. After solving, plot the curtailed power."
    # prompt = "run dynamic hosting capacity on the South Hero DN at 1400 hours on 16 Mar 2025 using a fair curtailment approach that minimizes the maximum curtailment at any bus, and then plot the resulting voltage profile"
    # prompt = "Run dynamic hosting capacity on the South Hero distribution network at 14:00 on March 16, 2025 using a fair curtailment strategy that minimizes the maximum curtailed power at any bus. Enforce both transformer loading and cable current limits to be 110%. Solve the model with IPOPT using a maximum of 200 iterations and a convergence tolerance of 1e-6. After solving, plot the resulting bus voltage profile."
    # prompt = "For the South Hero distribution network in Vermont at 14:00 on March 16, 2025, run dynamic hosting capacity with a balanced curtailment strategy to ensure fair distribution, using solar irradiance from that day, while keeping bus voltages between 0.94 and 1.06 per unit, limiting transformer loading to 105%, enforcing cable current limits at 10% above nominal rating, and then plot the voltage profile."
    # prompt = "run a balanced dynamic hosting capacity study on the South Hero electric feeder scheduled for 2025-03-16 14:00 EDT, use solar data for that time, make sure cable currents do not exceed 112 percent of their rating, and afterwards do a sanity check to highlight any buses operating outside normal limits"
    # prompt = "Do L1 current infeasibility analysis for the South Hero system in Vermont and plot the infeasible currents at 2:00 pm on the 16th day of March, 2025 with without considering voltage, current and transformer limits. Then report the top 5 buses with highest infeasible currents and check if any buses violate voltage limits of 5 percent difference around the nominal."
    # prompt= "Perform a smooth, distributed current infeasibility analysis on the South Hero feeder in Vermont at 14:00 EDT on 2025-03-16 with solar data. Enforce bus voltage magnitudes within 0.94–1.06 p.u., with special load buses [1, 25, 67] constrained tighter to 0.97–1.01 p.u. Apply transformer loading limits of 107% and cable current limits of 110% of their ratings. Use the IPOPT solver with a tolerance of 1e-6 and a maximum of 300 iterations. Report the top five buses with the highest infeasible currents and generate both the updated voltage profile plot and the infeasible current plot."
   
    
    # === Initialize Components ===
    registry = SharedRegistry()
    loader = NetworkLoader(registry)
    analyzer = NetworkAnalyzer(registry)
    simulator = NetworkSimulator(registry)  
    pv_analyzer = PVAnalyzer()
    pv_loader = PVLoader()
    pv_powerflow = PVPowerflow()
    GIS_tools = check_geojson
    notification_system = NotificationSystem()

    model_client = BaseClient.from_cfg({
        "client": client,
        "model": model,
        "temperature": 0.1,
    })
    messages = Messages()

    # === Define Base Toolsets ===
    toolsets = [loader,
            analyzer,
            simulator,
            pv_loader,
            pv_powerflow,
            pv_analyzer,
            GIS_tools,
            notification_system]
    
    # Print the number of functions in each toolset
    for toolset in toolsets:
        functions = [func for func in dir(toolset) if callable(getattr(toolset, func)) and not func.startswith("__")]
        print(f"Toolset: {toolset.__class__.__name__}, Number of functions: {len(functions)}")
        
    # === RAG Context Retrieval (if enabled) ===
    rag_context = None
    if config.ENABLE_RAG:
        from agent_core.agent_rag import RAG_PDF
        print(f"[Info] RAG is enabled. Initializing index from: {config.rag_dir}")
        rag_toolset = RAG_PDF(rag_dir=config.rag_dir)
        rag_context = rag_toolset.rag_search(prompt)
        toolsets.append(rag_toolset)

    # === Workflow Selection (if enabled) ===
    workflow = None
    if config.ENABLE_WORKFLOW:
        from agent_core.workflow_matcher import get_workflow

        workflow = get_workflow(
            prompt=prompt,
            use_workflow=config.ENABLE_WORKFLOW,
            use_matcher=config.USE_EMBEDDING_MATCHER,
            workflow_file=config.workflow_file,
            match_mode=match_mode,
            match_model=match_model,
            top_k=5,
            llm_client = model_client if match_mode in {"llm", "llm+embed"} else None
        )

    # === Create the Agent ===
    agent = SingleAgent(
        api=client,
        name="single_agent",
        model_client=model_client,
        messages=messages,
        toolsets_list=toolsets,
        system_message="You are a power system assistant. You must ask 'Would you like to enable notifications and I'll let you know when a plan is ready or code is ready for review?' if the user hasn't specified preference. If enabled, use the `notify_user` tool to inform the user when a plan is ready or when code is ready for review.",
        workflow=workflow,
        rag_context=rag_context  
    )
        
    # === Capture and Run ===
    buffer = io.StringIO()
    tee_stream = Tee(sys.stdout, buffer)

    with redirect_stdout(tee_stream):
        response = agent.run_query(prompt)
        print(response)

    std_output = buffer.getvalue()
    proposed, executed = extract_tool_calls(std_output)

    print("\n=== Executed Tool Calls (in order) ===")
    if not executed:
        print("[None detected]")
    else:
        for i, call in enumerate(executed, 1):
            name = call["name"]
            args = json.dumps(call["args"], ensure_ascii=False)
            print(f"{i}. {name}{args}")


# === CLI entry point ===
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Grid Agent")
    parser.add_argument(
        '--client',
        default='openai',
        help='Client to use (e.g., anthropic, openai, ollama)')
    parser.add_argument(
        '--model',
        default='gpt-5-mini',
        help='o3, o4-mini')
    parser.add_argument(
        '--match_mode',
        default='llm+embed',
        choices=['local', 'openai', 'llm', 'llm+embed'],
        help='Workflow matching mode.')
    parser.add_argument(
        '--match_model',
        default='intfloat/e5-base-v2',
        help='Embedding model to use. See script for full list.')
    
    args, unknown = parser.parse_known_args()
    main(client=args.client, model=args.model, match_mode=args.match_mode, match_model=args.match_model)