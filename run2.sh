#!/bin/bash
# run_all.sh
# Script to run three Python scripts sequentially from post_analysis directory

set -e  # Exit immediately if a command exits with a non-zero status

echo "Running generate_agent_result_json.py..."
python post_analysis/generate_agent_result_json.py

echo "Running evaluator.py..."
python post_analysis/evaluator.py

echo "Running latex_table_generator.py..."
python post_analysis/latex_table_generator.py

echo "All scripts in post_analysis completed successfully."