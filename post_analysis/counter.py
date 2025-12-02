import os

root_dir = "output/logs_no_noise"  # root folder
log_count = 0
all_count = 0

for root, dirs, files in os.walk(root_dir):
    for file in files:
        all_count += 1
        if file.endswith(".log"):
            log_count += 1

print(f"📁 Root folder: {root_dir}")
print(f"Total .log files: {log_count}")
print(f"Total files (all types): {all_count}")
