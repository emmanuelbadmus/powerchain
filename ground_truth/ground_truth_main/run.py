import subprocess
import os
import sys
from pathlib import Path
from datetime import datetime
import time

def run_all_scripts(directory: str):
    this_script_name = Path(__file__).name
    exclude = {"merged.py", "merge.py", "generate_gts.py", "generate_workflow.py", this_script_name}

    py_files_to_run = sorted(
        [
            f for f in os.listdir(directory)
            if f.endswith(".py")
            and f.split(".")[0].isdigit()
            and f not in exclude
        ],
        key=lambda x: int(x.split(".")[0])
    )

    total_files = len(py_files_to_run)
    project_root = Path(directory).parent.parent.resolve()
    src_dir = project_root / "src"

    log_filename = "run.log"
    log_filepath = Path(directory) / log_filename
    
    print(f"Found {total_files} scripts to run. Log will be at: {log_filepath}")
    
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{str(project_root)}{os.pathsep}{str(src_dir)}{os.pathsep}{existing_pythonpath}"

    with open(log_filepath, 'w', encoding='utf-8') as log_file:
        log_file.write(f"Log started at {datetime.now().isoformat()}\n")
        log_file.write(f"Project root: {project_root}\n")
        log_file.write(f"Src directory: {src_dir}\n")
        log_file.write(f"Found {total_files} scripts to run.\n")
        
        total_run_start_time = time.perf_counter()

        for i, fname in enumerate(py_files_to_run, 1):
            print(f"Progress: [{i}/{total_files}] Running {fname}...", end='\r', flush=True)
            
            filepath = os.path.join(directory, fname)
            
            log_file.write(f"\n--- [Log for {fname} ({i}/{total_files})] ---\n")
            
            start_time = time.perf_counter()
            try:
                result = subprocess.run(
                    [sys.executable, filepath],
                    cwd=str(project_root),
                    env=env,
                    capture_output=True,
                    text=True
                )

                if result.stdout:
                    log_file.write(result.stdout)

                if result.returncode != 0:
                    error_message = f"\nError while running {fname} (exit code {result.returncode}):"
                    log_file.write(error_message + "\n")
                    if result.stderr:
                        log_file.write(result.stderr.strip() + "\n")

            except FileNotFoundError:
                error_msg = f"Error: Could not find script {fname}. Make sure it exists."
                log_file.write(error_msg + "\n")
            
            end_time = time.perf_counter()
            duration = end_time - start_time
            
            log_file.write(f"Execution time: {duration:.2f} seconds\n")
        
        total_run_end_time = time.perf_counter()
        total_duration = total_run_end_time - total_run_start_time

        log_file.write(f"\nTotal execution time for all scripts: {total_duration:.2f} seconds\n")
        log_file.write(f"Log finished at {datetime.now().isoformat()}\n")

    print(f"\nCompleted running all {total_files} scripts in {total_duration:.2f} seconds.")

if __name__ == "__main__":
    script_directory = os.path.dirname(os.path.abspath(__file__))
    run_all_scripts(script_directory)

