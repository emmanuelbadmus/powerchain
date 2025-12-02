import os
import sys
import io
import time
import argparse
from pathlib import Path
from contextlib import redirect_stdout

# --- Step 1: Parse All Command-Line Arguments First ---
# This ensures we know the entire configuration before importing any agent code.
def parse_arguments():
    parser = argparse.ArgumentParser(description="Grid Agent: Runs a single prompt and saves the raw output to a log file.")
    
    # Positional and ID arguments
    parser.add_argument("prompt", help="The user query/prompt to run.")
    parser.add_argument("--mode", required=True, help="The evaluation mode (e.g., 'm1', 'm2').")
    parser.add_argument("--model_slug", required=True, help="The slug for the model (e.g., 'openai-gpt-4o').")
    parser.add_argument("--prompt_id", required=True, help="The zero-padded ID for the prompt (e.g., '001').")
    parser.add_argument("--cycle", required=True, help="The zero-padded run/cycle number (e.g., '01').")
    
    # LLM configuration
    parser.add_argument("--client", required=True, help="LLM client to use.")
    parser.add_argument("--model", required=True, help="LLM model to use.")
    parser.add_argument("--temperature", type=float, default=0.1, help="LLM temperature.")

    # Feature flags
    parser.add_argument("--enable_rag", type=str, required=True, help="Enable RAG ('true' or 'false').")
    parser.add_argument("--enable_workflow", type=str, required=True, help="Enable workflow matching ('true' or 'false').")
    parser.add_argument("--use_embedding_matcher", type=str, required=True, help="Use embedding matcher ('true' or 'false').")
    parser.add_argument("--enable_tool_descriptions", type=str, required=True, help="Enable tool descriptions ('true' or 'false').")

    # Workflow matcher configuration
    parser.add_argument('--match_mode', default='local', help='Workflow matching mode.')
    parser.add_argument('--match_model', default='intfloat/e5-base-v2', help='Embedding model for matching.')
    # 👇 **NEW ARGUMENT ADDED HERE**
    parser.add_argument('--top_k', type=int, default=5, help='Top K results for workflow matching.')

    return parser.parse_args()

# Execute parsing immediately
args = parse_arguments()

# --- Step 2: Set Up Paths and Configuration ---
# This must happen AFTER parsing args and BEFORE importing agent modules.
os.environ["TOKENIZERS_PARALLELISM"] = "false"
BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
LOG_DIR = BASE_DIR / "output" / "logs"

sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(SRC_DIR))
import config

# Apply the configuration from the command line arguments
config.ENABLE_RAG = args.enable_rag.lower() == 'true'
config.ENABLE_WORKFLOW = args.enable_workflow.lower() == 'true'
config.USE_EMBEDDING_MATCHER = args.use_embedding_matcher.lower() == 'true'
config.ENABLE_TOOL_DESCRIPTIONS = args.enable_tool_descriptions.lower() == 'true'

# --- Step 3: Import Agent and Tool Modules ---
# Now that the config is set, these imports will use the correct values.
from agent_core.llm_clients.base_client import BaseClient
from agent_core.modules.messages import Messages
from agent_core.teams.single_agent import SingleAgent
from src.network.shared_registry import SharedRegistry
from src.network.network_loader import NetworkLoader
from src.network.network_analyzer import NetworkAnalyzer
from src.network.network_simulator import NetworkSimulator
from src.helper_func.geojson_func import check_geojson
from src.pv.pv_loader import PVLoader
from src.pv.pv_powerflow import PVPowerflow
from src.pv.pv_analyzer import PVAnalyzer

def run_and_log_prompt():
    """Initializes and runs the agent, capturing all stdout to a raw .log file."""
    
    # Prepare the log file path
    final_log_dir = LOG_DIR / args.mode / args.model_slug / args.prompt_id
    final_log_dir.mkdir(parents=True, exist_ok=True)
    log_path = final_log_dir / f"run_{args.cycle}.log"

    try:
        with open(log_path, "w", encoding="utf-8") as log_file, redirect_stdout(log_file):
            
            run_identifier = f"{args.mode}-{args.model_slug}-{args.prompt_id}-r{args.cycle}"
            print(f"--- Running: {run_identifier} ---")
            print(f"Query: {args.prompt}")
            print(f"Client: {args.client}, Model: {args.model}")
            # Log the configuration that was actually used for this run
            print(f"Config: TD={config.ENABLE_TOOL_DESCRIPTIONS}, WF={config.ENABLE_WORKFLOW}, EM={config.USE_EMBEDDING_MATCHER}, RAG={config.ENABLE_RAG}")
            print("-" * 20)

            # --- Agent Setup and Execution ---
            registry = SharedRegistry()
            toolsets = [NetworkLoader(registry), 
                        NetworkAnalyzer(registry), 
                        NetworkSimulator(registry), 
                        # PVAnalyzer(), 
                        # PVLoader(), 
                        # PVPowerflow(), 
                        # check_geojson
                        ]
            model_client = BaseClient.from_cfg({"client": args.client, "model": args.model, "temperature": args.temperature})
            messages = Messages()

            rag_context = None
            if config.ENABLE_RAG:
                try:
                    from agent_core.agent_rag import RAG_PDF
                    rag_toolset = RAG_PDF(rag_dir=config.rag_dir)
                    rag_context = rag_toolset.rag_search(args.prompt)
                    toolsets.append(rag_toolset)
                except Exception as e:
                    print(f"[WARNING] RAG module failed to initialize. Error: {e}")

            workflow = None
            if config.ENABLE_WORKFLOW:
                from agent_core.workflow_matcher import get_workflow
                workflow = get_workflow(
                    prompt=args.prompt, use_workflow=True, use_matcher=config.USE_EMBEDDING_MATCHER, 
                    workflow_file=config.workflow_file, match_mode=args.match_mode, match_model=args.match_model, 
                    # 👇 **UPDATED TO USE THE NEW ARGUMENT**
                    top_k=args.top_k, llm_client=model_client if args.match_mode in {"llm", "llm+embed"} else None
                )

            agent = SingleAgent(
                api=args.client, name="single_agent", 
                model_client=model_client, messages=messages, 
                toolsets_list=toolsets, 
                system_message="You are a power system assistant.", 
                workflow=workflow, rag_context=rag_context
            )
                
            agent.run_query(args.prompt)

    except Exception as e:
        # If any part fails, append the error to the log file
        with open(log_path, "a", encoding="utf-8") as log_file:
            log_file.write(f"\n\n--- SCRIPT EXECUTION FAILED ---\n")
            log_file.write(f"Error: {e}\n")


if __name__ == "__main__":
    run_and_log_prompt()