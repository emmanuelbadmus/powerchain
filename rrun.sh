#!/bin/bash
set -euo pipefail

# --- Error Handling ---
script_error() {
  echo "Error: Command failed on line $1 of rerun_connection_errors.sh"
  exit 1
}
trap 'script_error $LINENO' ERR

echo "--- Starting Re-run Script for Connection, Timeout, and Token Errors ---"

# --- Configuration (Must match your original run.sh) ---
PROMPT_FILE="488_queries.txt"

# Set maximum number of parallel jobs based on OS
if [[ "$(uname -s)" == "Darwin" ]]; then
    MAX_JOBS=$(sysctl -n hw.ncpu)
elif [[ "$(uname -s)" == "Linux" ]]; then
    MAX_JOBS=$(nproc)
elif [[ "$(uname -s)" == CYGWIN* || "$(uname -s)" == MINGW* ]]; then
    MAX_JOBS=$NUMBER_OF_PROCESSORS
else
    echo "--- Could not determine OS, defaulting to 4 parallel jobs ---"
    MAX_JOBS=4
fi
echo "--- Running with up to ${MAX_JOBS} parallel jobs ---"


# --- Load Prompts (Required by run_combo) ---
if [ ! -f "$PROMPT_FILE" ]; then
    echo "Error: Prompt file not found at '$PROMPT_FILE'" >&2
    exit 1
fi
declare -a PROMPTS
while IFS= read -r line; do
  PROMPTS+=("$line")
done < <(grep -v '^[[:space:]]*$' "$PROMPT_FILE" | sed -E 's/^[[:space:]]*[0-9]+:[[:space:]]*"([^"]+)".*$/\1/')
echo "--- Prompts parsed successfully from ${PROMPT_FILE} ---"


# --- Helper Functions (Copied from your original script) ---
slugify() {
  echo "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g'
}

run_combo() {
  local cycle="$1" idx="$2" mode="$3" client="$4" model="$5" top_k="$6"
  
  if [[ -z "${PROMPTS[$idx]+x}" ]]; then
    echo "Warning: Prompt index ${idx} is out of bounds. Skipping."
    return
  fi
  local prompt="${PROMPTS[$idx]}"
  
  local prompt_id=$(printf "%03d" $((idx+1)))
  local cycle_num=$(printf "%02d" "$cycle")
  local model_slug=$(slugify "${client}-${model}")

  local final_mode_name="$mode"
  if [[ "$mode" == "m4" ]]; then
    final_mode_name="${mode}_k${top_k}"
  fi

  local mode_config
  case "$mode" in
    m1) mode_config="false:false:false:false" ;;
    m2) mode_config="true:false:false:false" ;;
    m3) mode_config="true:true:false:false" ;;
    m4) mode_config="true:true:true:false" ;;
    m5) mode_config="true:false:false:true" ;;
    *)
      echo "Error: Unknown base mode '$mode' for prompt ${prompt_id}" >&2
      exit 1
      ;;
  esac
  
  IFS=':' read -r enable_td enable_wf use_em enable_rag <<< "$mode_config"

  local log_dir="output/logs/${final_mode_name}/${model_slug}/${prompt_id}"
  local log_file="${log_dir}/run_${cycle_num}.log"
  mkdir -p "$log_dir"

  local python_cmd=(
    python single_prompt_runner.py "${prompt}"
    --mode "$final_mode_name"
    --model_slug "$model_slug"
    --prompt_id "$prompt_id"
    --cycle "$cycle_num"
    --client "$client"
    --model "$model"
    --enable_tool_descriptions "$enable_td"
    --enable_workflow "$enable_wf"
    --use_embedding_matcher "$use_em"
    --enable_rag "$enable_rag"
    --top_k "$top_k"
  )
  
  echo "Re-running: Mode=${final_mode_name}, Model=${model_slug}, Prompt=${prompt_id}, Run=${cycle_num}"
  "${python_cmd[@]}" > "$log_file" 2>&1
  
  echo "--- Finished Re-run: Mode=${final_mode_name}, Model=${model_slug}, Prompt=${prompt_id}, Run=${cycle_num}"
}

# --- Main Execution Logic ---
main() {
    echo
    echo "--- Searching for logs with connection, timeout, or token limit errors ---"
    
    local failed_logs=()
    # Use grep with multiple -e flags to find any of the specified error messages.
    # The search is case-insensitive (-i) for broader matching.
    while IFS= read -r line; do
        failed_logs+=("$line")
    done < <(grep -rli \
      -e "Error: Connection error." \
      -e "context_length_exceeded" \
      -e "Error: Request timed out." \
      -e "upstream connect error" \
      -e "Error: Error code: 403" \
      "output/" 2>/dev/null || true)

    if [ ${#failed_logs[@]} -eq 0 ]; then
      echo "--- No logs with the specified errors found. Nothing to do. ---"
      exit 0
    fi

    echo "--- Found ${#failed_logs[@]} logs with recoverable errors. Re-running jobs... ---"
    
    for log_path in "${failed_logs[@]}"; do
      echo "Processing failed log: $log_path"
      
      local parts_string
      parts_string=$(echo "$log_path" | sed -E 's|output/logs/([^/]+)/([^/]+)/([^/]+)/run_([0-9]+)\.log|\1 \2 \3 \4|')
      read -r mode_name model_slug prompt_id cycle <<< "$parts_string"

      local base_mode
      local top_k_val
      if [[ "$mode_name" == *_k* ]]; then
        base_mode=$(echo "$mode_name" | cut -d'_' -f1)
        top_k_val=$(echo "$mode_name" | sed 's/.*_k//')
      else
        base_mode="$mode_name"
        top_k_val=5
      fi

      local prompt_idx=$((10#$prompt_id - 1))
      
      local client
      local model
      if [[ "$model_slug" == "openai-"* ]]; then
          client="openai"
          model="${model_slug#openai-}"
      else
          echo "Error: Could not determine client/model from slug '${model_slug}'"
          continue
      fi
      
      echo "  -> Deleting old log and preparing to re-run..."
      rm "$log_path"
      
      while (( $(jobs -p | wc -l) >= MAX_JOBS )); do
        sleep 1
      done
      
      run_combo "$((10#$cycle))" "$prompt_idx" "$base_mode" "$client" "$model" "$top_k_val" &
    done
    
    wait
    echo
    echo "--- All re-run jobs for specified errors are complete. ---"
}

main
exit 0

