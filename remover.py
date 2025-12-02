import shutil
from pathlib import Path

# --- Source and destination folders ---
sources = [
    Path("logs_r1_r2"),       # prompts 1–200
    Path("logs_r2_200+"),     # prompts 201–406
    Path("logs_r2_407_488"),  # prompts 407–488
]
dst = Path("logs_r2")

# --- Ensure destination exists ---
dst.mkdir(exist_ok=True)

# --- Valid substructure ---
valid_modes  = {"m2", "m3", "m4_k5"}
valid_models = {"openai-gpt-4o", "openai-gpt-4o-mini"}

# --- Track copied, missing, duplicates ---
copied = 0
found = set()
missing = set()

def scan_and_copy(src):
    global copied
    for mode in valid_modes:
        for model in valid_models:
            for i in range(1, 489):  # 1–488 inclusive
                rel_path = f"{mode}/{model}/{i:03d}/run_02.log"
                src_file = src / rel_path
                dst_file = dst / rel_path

                if src_file.exists():
                    # Avoid duplicate copies
                    if rel_path in found:
                        continue
                    dst_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_file, dst_file)
                    copied += 1
                    found.add(rel_path)
                else:
                    missing.add(rel_path)

print("📂 Copying valid logs from all sources...")
for src in sources:
    print(f"   → Scanning {src}")
    scan_and_copy(src)

# --- Compute final missing after all sources ---
missing -= found

expected_total = 3 * 2 * 488  # 2928 expected
print(f"\n✅ Total copied run_02.log files: {copied}")
print(f"🧮 Expected total = {expected_total}")

if copied == expected_total:
    print("🎯 Perfect match!")
elif copied < expected_total:
    print(f"⚠️ Missing {expected_total - copied} files.")
else:
    print(f"⚠️ Unexpected extras: {copied - expected_total}")

# --- Show any truly missing files (after all sources checked) ---
if missing:
    print(f"\n⚠️ Missing {len(missing)} files after scanning all sources (first 10):")
    for m in sorted(list(missing))[:10]:
        print(f"  - {m}")
else:
    print("\n✅ No missing files after all sources.")
