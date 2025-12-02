#!/bin/bash
# The 'x' flag has been removed to make the output cleaner.
set -euo pipefail

script_error() {
  echo "Error: Command failed on line $1 of run.sh"
  exit 1
}
trap 'script_error $LINENO' ERR

echo "--- Starting Log Generation ---"

# --- Configuration ---
CYCLE_START="${CYCLE_START:-1}"
CYCLE_END="${CYCLE_END:-1}"
NTFY_TOPIC="LLM_Script_PENG"
PROMPT_FILE="30_queries.txt"
# SELECTED_PROMPT_IDS=({0..487})
SELECTED_PROMPT_IDS=({0..29})
TOP_K_LIST=(1 2 3 5 8 10 20)
# TOP_K_LIST=(5)
CM_LIST=(
  # "openai:gpt-4o-mini"
  # "openai:gpt-4o"
  # "openai:gpt-5-mini"
  # "openai:gpt-5"
  # "openai:o4-mini"
  # "openai:o3"
  # "ollama:qwen3:8b"
  # "ollama:qwen2.5:7b"
  "vllm:qwen3:8b"
)
# MODE_LIST=("m1" "m2" "m3" "m4" "m5")
MODE_LIST=("m4")


# Set maximum number of parallel jobs
if [[ "${CM_LIST[*]}" =~ "ollama:" ]]; then
  # If using ollama models, force sequential execution
  MAX_JOBS=1
else
  # Otherwise, determine parallel jobs based on OS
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
fi

echo "--- Running with up to ${MAX_JOBS} parallel jobs ---"

if (( CYCLE_START > CYCLE_END )); then
  echo "Error: CYCLE_START ($CYCLE_START) cannot be greater than CYCLE_END ($CYCLE_END)." >&2
  exit 1
fi

if [ ! -f "$PROMPT_FILE" ]; then
    echo "Error: Prompt file not found at '$PROMPT_FILE'" >&2
    exit 1
fi

declare -a PROMPTS
# Use a compatible 'while read' loop instead of 'mapfile'
while IFS= read -r line; do
  PROMPTS+=("$line")
done < <(grep -v '^[[:space:]]*$' "$PROMPT_FILE" | sed -E 's/^[[:space:]]*[0-9]+:[[:space:]]*"([^"]+)".*$/\1/')
echo "--- Prompts parsed successfully from ${PROMPT_FILE} ---"

slugify() {
  echo "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g'
}

run_combo() {
  local cycle="$1" idx="$2" mode="$3" client="$4" model="$5" top_k="$6"
  
  if [[ -z "${PROMPTS[$idx]+x}" ]]; then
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

  # Replaced associative array with a compatible 'case' statement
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
  
  # *** ADDED LOGGING HERE ***
  echo "--- Starting: Mode=${final_mode_name}, Model=${model_slug}, Prompt=${prompt_id}, Run=${cycle_num}, TopK=${top_k}"
  
  "${python_cmd[@]}" > "$log_file" 2>&1
  
  echo "--- Finished: Mode=${final_mode_name}, Model=${model_slug}, Prompt=${prompt_id}, Run=${cycle_num}, TopK=${top_k}"
}

run_for_k() {
    local r="$1" idx="$2" mode="$3" k="$4"
    for cm in "${CM_LIST[@]}"; do
        IFS=':' read -r client model <<< "$cm"
        
        # If running sequentially (MAX_JOBS=1), just execute and wait.
        # Otherwise, use job control for parallel execution.
        if (( MAX_JOBS == 1 )); then
          run_combo "$r" "$idx" "$mode" "$client" "$model" "$k"
        else
          # This loop ensures we don't exceed the MAX_JOBS limit
          while (( $(jobs -p | wc -l) >= MAX_JOBS )); do
            # Use 'sleep' for universal compatibility instead of 'wait -n'
            sleep 1
          done
          run_combo "$r" "$idx" "$mode" "$client" "$model" "$k" &
        fi
    done
}

run_selected_prompts() {
  for r in $(seq "$CYCLE_START" "$CYCLE_END"); do
    echo "===== Cycle $(printf "%02d" "$r") of $(printf "%02d" "$CYCLE_END") ====="
    for idx in "${SELECTED_PROMPT_IDS[@]}"; do
      for mode in "${MODE_LIST[@]}"; do
        if [[ "$mode" != "m4" ]]; then
          run_for_k "$r" "$idx" "$mode" 5
        else
          for k in "${TOP_K_LIST[@]}"; do
            run_for_k "$r" "$idx" "$mode" "$k"
          done
        fi
      done
    done
  done
  # Wait for any remaining background jobs to finish before proceeding
  wait
}

rerun_failed_jobs() {
  local attempt=1
  while true; do
    echo
    echo "--- Checking for Failed Logs (Retry Attempt ${attempt}) ---"
    
    local failed_logs=()
    while IFS= read -r line; do
        failed_logs+=("$line")
    done < <(grep -rl -e "--- SCRIPT EXECUTION FAILED ---" "output/" | xargs -r grep -l -e "Error: Connection error." -e "MaxRetryError" -e "Error: Request timed out." -e "Error: Error code: 403" 2>/dev/null || true)

    if [ ${#failed_logs[@]} -eq 0 ]; then
      echo "--- No more connection or retry errors found. Auto-retry complete. ---"
      break
    fi

    echo "--- Found ${#failed_logs[@]} logs with recoverable errors. Re-running... ---"
    
    for log_path in "${failed_logs[@]}"; do
      echo "Re-running job from failed log: $log_path"
      
      local parts_string=$(echo "$log_path" | sed -E 's|output/[^/]+/([^/]+)/([^/]+)/([^/]+)/run_([0-9]+)\.log|\1 \2 \3 \4|')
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
      local client=$(echo "$model_slug" | cut -d'-' -f1)
      local model=$(echo "$model_slug" | sed "s/^${client}-//")

      echo "  -> Deleting old log and re-running with: BaseMode=${base_mode}, TopK=${top_k_val}..."
      rm "$log_path"
      
      # Use the same sequential/parallel logic as in run_for_k
      if (( MAX_JOBS == 1 )); then
          run_combo "$((10#$cycle))" "$prompt_idx" "$base_mode" "$client" "$model" "$top_k_val"
      else
          while (( $(jobs -p | wc -l) >= MAX_JOBS )); do
            sleep 1
          done
          run_combo "$((10#$cycle))" "$prompt_idx" "$base_mode" "$client" "$model" "$top_k_val" &
      fi
    done
    
    wait
    echo "--- Re-run attempt ${attempt} complete. ---"
    attempt=$((attempt + 1))
  done
}

print_done_message() {
    local cycles=$(( CYCLE_END - CYCLE_START + 1 ))
    local n_prompts=${#SELECTED_PROMPT_IDS[@]}
    local n_models=${#CM_LIST[@]}
    local n_m4_variations=${#TOP_K_LIST[@]}
    
    # Calculate mode variations based on actual MODE_LIST content
    local mode_variations=0
    for mode in "${MODE_LIST[@]}"; do
        if [[ "$mode" == "m4" ]]; then
            mode_variations=$(( mode_variations + n_m4_variations ))
        else
            mode_variations=$(( mode_variations + 1 ))
        fi
    done

    local total_runs=$(( cycles * n_prompts * n_models * mode_variations ))

    echo
    echo "=== Log Generation Complete ==="
    echo "Timestamp: $(date -Iseconds)"
    echo "Cycles: ${cycles}, Prompts: ${n_prompts}, Models: ${n_models}, Mode Variations: ${mode_variations}"
    echo "Total raw logs to be created: ${total_runs}"
    echo "Next step: Run 'python generate_reports.py'"
}

send_notification() {
  local duration_seconds="$1"
  local total_runs="$2"

  if ! command -v curl &> /dev/null; then
    echo "--- curl is not installed. Skipping push notification. ---"
    return
  fi
  if [[ "$NTFY_TOPIC" == "your-unique-topic-name-here" || -z "$NTFY_TOPIC" ]]; then
    echo "--- NTFY_TOPIC is not set. Skipping push notification. ---"
    return
  fi

  local title="✅ Script Finished!"
  local message="Log generation complete for ${total_runs} runs. Total time: ${duration_seconds}s."
  
  curl -s \
    -H "Title: ${title}" \
    -H "Priority: default" \
    -H "Tags: tada" \
    -d "${message}" \
    "https://ntfy.sh/${NTFY_TOPIC}" > /dev/null
  
  echo "--- Sent completion notification. ---"
}

main() {
  local start_time=$(date +%s)

  run_selected_prompts
  rerun_failed_jobs
  
  # Calculate total runs for the message
  local n_prompts=${#SELECTED_PROMPT_IDS[@]}
  local n_models=${#CM_LIST[@]}
  local mode_variations_count=0
    for mode in "${MODE_LIST[@]}"; do
        if [[ "$mode" == "m4" ]]; then
            mode_variations_count=$(( mode_variations_count + ${#TOP_K_LIST[@]} ))
        else
            mode_variations_count=$(( mode_variations_count + 1 ))
        fi
    done
  local total_runs=$(( n_prompts * n_models * mode_variations_count ))

  print_done_message
  
  local end_time=$(date +%s)
  local duration=$((end_time - start_time))
  echo
  echo "--- Total Execution Time: ${duration} seconds ---"
  
  send_notification "$duration" "$total_runs"
  exit 0
}

main

