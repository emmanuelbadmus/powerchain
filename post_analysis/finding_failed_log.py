import os
import sys
import re

# --- Configuration ---
# --- UPDATED: Scans the correct directories ---
# The line for your specific logs has been uncommented.
DIRECTORIES_TO_SCAN = [
    './output/logs',
    # './output/logs_1',
    # './output/logs_no_noise',
    # './output/logs_with_noise_tools_and_workflows',
    # './output/logs_with_noise_workflow'
]

# --- ALTERNATIVE (More Robust): ---
# To make this script behave exactly like the bash script, you could
# replace the list above with just the parent directory and let os.walk handle it.
# DIRECTORIES_TO_SCAN = ['./output/']


# --- List of phrases that indicate a re-run might succeed ---
RECOVERABLE_ERROR_PHRASES = [
    "Error: Connection error.",
    "MaxRetryError",
    "Error: Request timed out.",
    # "context_length_exceeded",
]
# -------------------------------------------------------------------

FAILURE_MARKER = "--- SCRIPT EXECUTION FAILED ---"

def normalize_text(text):
    """
    Converts text to lowercase and removes all non-alphanumeric characters.
    This makes the search immune to whitespace, punctuation, and case issues.
    """
    return re.sub(r'[^a-z0-9]', '', text.lower())

# Normalize the search phrases once
normalized_failure_marker = normalize_text(FAILURE_MARKER)
normalized_recoverable_phrases = [normalize_text(p) for p in RECOVERABLE_ERROR_PHRASES]


def find_rerunnable_logs():
    """
    Scans specified directories for logs that failed with an error
    that might be resolved by re-running the script.
    """
    all_failed_logs = []
    total_log_files_found = 0

    print("--- Searching for Logs with Recoverable Errors ---")
    print(f"Targeting errors containing any of: {RECOVERABLE_ERROR_PHRASES}")

    for directory in DIRECTORIES_TO_SCAN:
        print(f"\n🔍 Scanning directory: {directory}")
        if not os.path.isdir(directory):
            print(f"⚠️ WARNING: The directory '{directory}' does not exist, skipping.")
            continue

        for dirpath, _, filenames in os.walk(directory):
            for filename in filenames:
                if filename.endswith('.log'):
                    total_log_files_found += 1
                    file_path = os.path.join(dirpath, filename)
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                        
                        normalized_content = normalize_text(content)

                        # Check if the primary failure marker exists
                        if normalized_failure_marker in normalized_content:
                            # If it failed, check if it was for a recoverable reason
                            for phrase in normalized_recoverable_phrases:
                                if phrase in normalized_content:
                                    all_failed_logs.append(file_path)
                                    # Found a match, no need to check other phrases for this file
                                    break 

                    except Exception as e:
                        print(f"Could not read file {file_path}: {e}")

    print("=" * 40)
    print("\n--- SCAN COMPLETE ---")
    print(f"🔎 Scanned a total of {total_log_files_found} '.log' files across all directories.")

    if all_failed_logs:
        print(f"🚨 Found {len(all_failed_logs)} total log(s) with errors that could be fixed by a re-run:")
        for log_path in sorted(all_failed_logs): # Sorted for easier reading
            print(log_path)
    else:
        print("✅ No logs with known recoverable failures were found.")


if __name__ == "__main__":
    find_rerunnable_logs()
