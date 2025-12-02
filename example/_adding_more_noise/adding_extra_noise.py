import json
import random
from pathlib import Path

def main():
    # --- File Paths ---
    base_dir = Path("example/_adding_more_noise_to_example_workflow")
    base_dir.mkdir(parents=True, exist_ok=True)
    
    # Existing 10 original workflows (IDs 001-010)
    example_file = Path("example/example_workflow/merged.json")
    # Existing 10 noise workflows (IDs 001-010)
    noise_file = Path("example/example_noise_workflow/merged.json")
    # New 80 extra noise workflows
    extra_noise_file = Path("example/_adding_more_noise/extra_noise.json")
    
    output_file = Path("example/_adding_more_noise/merged_with_extra_noise.json")

    # --- Load Data ---
    try:
        with open(example_file, "r") as f:
            example_data = json.load(f)
        with open(noise_file, "r") as f:
            initial_noise_data = json.load(f)
        with open(extra_noise_file, "r") as f:
            extra_noise_data = json.load(f)
    except FileNotFoundError as e:
        print(f"Error: One of the input files was not found: {e}")
        return
    except json.JSONDecodeError:
        print("Error: Failed to decode JSON from one of the input files.")
        return

    # --- Prepare Data Structures ---
    
    # 1. Map the 10 base workflows for easy lookup
    example_map = {item["id"]: item for item in example_data}
    example_ids_sorted = [f"{i:03d}" for i in range(1, 11)]

    # 2. Combine the 10 initial noise and 80 extra noise = 90 total noise items
    all_noise_data = initial_noise_data + extra_noise_data
    
    # Check counts before proceeding
    if len(example_data) != 10 or len(all_noise_data) != 90:
        print(f"Error: Expected 10 example workflows and 90 total noise workflows, found {len(example_data)} and {len(all_noise_data)}.")
        return

    random.seed(42)  # fixed seed for reproducibility
    
    # 3. Shuffle the 90 noise items randomly
    random.shuffle(all_noise_data)
    
    # --- Interleave and Re-ID (1 Base : 9 Noise Ratio) ---
    merged = []
    noise_index = 0
    new_id = 1
    
    # The logic interleaves 1 base example with 9 noise examples, 10 times.
    for ex_id in example_ids_sorted:
        # Add the 1 base example
        base_copy = dict(example_map[ex_id])
        base_copy["id"] = f"{new_id:03d}"
        merged.append(base_copy)
        new_id += 1

        # Add 9 noise examples
        for _ in range(9):
            noise_item = all_noise_data[noise_index]
            noise_copy = dict(noise_item)
            noise_copy["id"] = f"{new_id:03d}"
            merged.append(noise_copy)
            new_id += 1
            noise_index += 1

    # --- Save Output ---
    with open(output_file, "w") as f:
        json.dump(merged, f, indent=2)

    print(f"Successfully created {output_file} with {len(merged)} entries (10 original, 90 noise).")

if __name__ == "__main__":
    main()