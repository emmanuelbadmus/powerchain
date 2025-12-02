import json
import random
from pathlib import Path

def main():
    base_dir = Path("example/_adding_nose_to_example_workflow")
    base_dir.mkdir(parents=True, exist_ok=True)

    example_file = Path("example/example_workflow/merged.json")
    noise_file = Path("example/example_noise_workflow/merged.json")
    output_file = base_dir / "merged_with_noise.json"

    with open(example_file, "r") as f:
        example_data = json.load(f)
    with open(noise_file, "r") as f:
        noise_data = json.load(f)

    # Ensure both have same id range 001–010
    example_map = {item["id"]: item for item in example_data}
    noise_map = {item["id"]: item for item in noise_data}

    merged = []
    random.seed(42)  # fixed seed for reproducibility

    new_id = 1
    for i in range(1, 11):
        id_str = f"{i:03d}"

        if random.choice([True, False]):
            chosen = example_map[id_str]
            other = noise_map[id_str]
        else:
            chosen = noise_map[id_str]
            other = example_map[id_str]

        # assign new ids
        chosen_copy = dict(chosen)
        chosen_copy["id"] = f"{new_id:03d}"
        merged.append(chosen_copy)
        new_id += 1

        other_copy = dict(other)
        other_copy["id"] = f"{new_id:03d}"
        merged.append(other_copy)
        new_id += 1

    with open(output_file, "w") as f:
        json.dump(merged, f, indent=2)

    print(f"Successfully created {output_file} with {len(merged)} entries")

if __name__ == "__main__":
    main()
