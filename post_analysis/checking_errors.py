import os
import collections

# --- Configuration ---
# --- UPDATED: Now a list of directories to scan ---
LOG_DIRECTORIES = [
    'logs_gpt',
]


# The exact phrase that marks the beginning of an error section in your logs.
FAILURE_MARKER = '--- SCRIPT EXECUTION FAILED ---'

# Define the output file for the report
OUTPUT_FILE = 'error_analysis_report.txt'


def analyze_log_errors():
    """
    Scans multiple directories for .log files, identifies failures, aggregates
    the unique error messages, and saves the report to a file.
    """
    print(f"--- Starting Error Analysis ---")
    
    error_summary = collections.defaultdict(list)
    total_logs_scanned = 0
    total_failures_found = 0

    # --- NEW: Loop over each specified directory ---
    for log_dir in LOG_DIRECTORIES:
        print(f"\nScanning directory: '{log_dir}'...")
        if not os.path.isdir(log_dir):
            print(f"❌ Warning: The specified directory does not exist, skipping: {log_dir}")
            continue

        for root, _, filenames in os.walk(log_dir):
            for filename in filenames:
                if filename.endswith('.log'):
                    total_logs_scanned += 1
                    file_path = os.path.join(root, filename)
                    
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                        
                        marker_position = content.find(FAILURE_MARKER)
                        
                        if marker_position != -1:
                            total_failures_found += 1
                            
                            error_content = content[marker_position + len(FAILURE_MARKER):].strip()
                            
                            error_lines = [line.strip() for line in error_content.splitlines() if line.strip()]
                            
                            if error_lines:
                                primary_error_message = error_lines[0]
                                error_summary[primary_error_message].append(file_path)
                            else:
                                error_summary["[EMPTY ERROR MESSAGE]"].append(file_path)

                    except Exception as e:
                        print(f"⚠️ Warning: Could not read or process file {file_path}: {e}")

    # Build the report as a list of strings
    report_lines = []
    report_lines.append("--- Analysis Complete ---")
    report_lines.append(f"🔎 Scanned a total of {total_logs_scanned} '.log' files across {len(LOG_DIRECTORIES)} director(y/ies).")
    report_lines.append(f"🚨 Found {total_failures_found} total logs with the failure marker.")

    if not error_summary:
        report_lines.append("\n✅ No unique error types were identified.")
    else:
        report_lines.append("\n--- Summary of Unique Error Types ---")
        # Sort errors by the number of occurrences, descending
        sorted_errors = sorted(error_summary.items(), key=lambda item: len(item[1]), reverse=True)
        
        for i, (error_type, files) in enumerate(sorted_errors, 1):
            report_lines.append(f"\n{i}. Error Type: {error_type}")
            report_lines.append(f"   - Occurrences: {len(files)}")
            report_lines.append(f"   - Files Affected:")
            for file_path in files:
                report_lines.append(f"     - {file_path}")

    # Write the generated report to the output file
    try:
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
        print(f"\n✅ Report successfully saved to '{OUTPUT_FILE}'")
    except Exception as e:
        print(f"\n❌ Error: Could not write the report to file: {e}")

if __name__ == "__main__":
    analyze_log_errors()

