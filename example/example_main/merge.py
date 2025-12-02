import os

def merge_py_files(directory, output_filename="merged.py", exclude=None):
    """
    Merges all .py files in a given directory into a single output file,
    excluding files in the exclude list.
    """
    # Default set of files to exclude from the merge
    if exclude is None:
        # We also exclude the output file itself to prevent it from merging itself on subsequent runs
        exclude = {"generate_workflow.py", "merge.py", output_filename, "run.py"}

    output_file_path = os.path.join(directory, output_filename)

    # List all python files in the directory, filtering out the excluded ones
    py_files = [
        f for f in os.listdir(directory)
        if f.endswith(".py") and f not in exclude
    ]

    # Sort files: numeric names first (1.py, 2.py), then alphabetically
    py_files.sort(
        key=lambda x: (0, int(x.split(".")[0])) if x.split(".")[0].isdigit() else (1, x)
    )

    # Write the content of each sorted file into the output file
    with open(output_file_path, "w") as outfile:
        for fname in py_files:
            infile_path = os.path.join(directory, fname)
            with open(infile_path, "r") as infile:
                outfile.write(f"# >>> Start of {fname}\n")
                outfile.write(infile.read())
                outfile.write(f"\n# >>> End of {fname}\n\n")

    print(f"Merged {len(py_files)} files into {output_file_path}")

if __name__ == "__main__":
    # Determine the absolute path of the directory containing this script
    script_directory = os.path.dirname(os.path.abspath(__file__))
    
    # Call the merge function on the script's own directory
    merge_py_files(script_directory)