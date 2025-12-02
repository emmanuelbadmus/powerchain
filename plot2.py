import matplotlib.pyplot as plt
import numpy as np
import os

# --- Configuration ---
SAVE_AS_PDF = False  # Set to True to save as PDF, False for PNG
OUTPUT_DPI = 300     # Set the DPI for the output image
OUTPUT_DIR = 'plots' # Directory to save the output file

# --- Data Setup ---
models = ["GPT-4o m", "GPT-4o", "GPT-5 m", "GPT-5", "o4 m", "o3", "Qwen2.5 7B", "Qwen3 8B"]
modes = ["ZeroCtx", "PCM", "PCM+RAG", r"PCO$_5$", "PC"]
task_groups = ["Simple Tasks", "Medium Tasks", "Hard Tasks"]

# P@1 (Success Rate) Data
P1_blocks = [
    # Tasks 1-10
    [[0.70, 0.70, 0.70, 0.84, 0.84, 0.82, 0.60, 0.50], [0.90, 0.90, 1.00, 1.00, 1.00, 1.00, 0.60, 0.80], [0.98, 0.98, 1.00, 1.00, 1.00, 1.00, 0.62, 0.90], [0.90, 1.00, 0.98, 1.00, 1.00, 1.00, 0.78, 0.90], [0.90, 1.00, 0.98, 1.00, 1.00, 1.00, 0.80, 0.90]],
    # Tasks 11-20
    [[0.10, 0.10, 0.08, 0.20, 0.10, 0.08, 0.10, 0.10], [0.12, 0.44, 0.60, 0.82, 0.54, 0.62, 0.10, 0.10], [0.16, 0.30, 0.56, 0.72, 0.50, 0.56, 0.10, 0.10], [0.26, 0.60, 0.90, 0.78, 0.72, 0.92, 0.14, 0.20], [0.28, 0.68, 0.90, 0.98, 0.72, 0.92, 0.10, 0.20]],
    # Tasks 21-30
    [[0.00, 0.00, 0.02, 0.10, 0.04, 0.06, 0.00, 0.00], [0.16, 0.30, 0.38, 0.62, 0.38, 0.18, 0.00, 0.00], [0.04, 0.18, 0.34, 0.40, 0.32, 0.26, 0.00, 0.00], [0.38, 0.68, 0.74, 0.66, 0.64, 0.76, 0.12, 0.10], [0.46, 0.66, 0.74, 0.80, 0.66, 0.76, 0.00, 0.00]]
]

# Pr (Precision) Data
Pr_blocks = [
    # Tasks 1-10
    [[0.00, 0.46, 0.58, 0.64, 0.70, 0.62, 0.00, 0.00], [0.00, 0.76, 0.78, 0.70, 0.70, 0.70, 0.00, 0.30], [0.10, 0.74, 0.72, 0.70, 0.70, 0.70, 0.00, 0.00], [0.70, 0.90, 0.90, 1.00, 1.00, 1.00, 0.48, 0.60], [0.70, 0.90, 0.88, 1.00, 0.96, 1.00, 0.20, 0.70]],
    # Tasks 11-20
    [[0.00, 0.06, 0.00, 0.00, 0.02, 0.00, 0.00, 0.00], [0.00, 0.00, 0.00, 0.00, 0.04, 0.02, 0.00, 0.10], [0.06, 0.00, 0.00, 0.00, 0.02, 0.00, 0.00, 0.10], [0.06, 0.30, 0.36, 0.46, 0.44, 0.62, 0.12, 0.20], [0.16, 0.24, 0.28, 0.52, 0.46, 0.64, 0.00, 0.10]],
    # Tasks 21-30
    [[0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00], [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00], [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00], [0.26, 0.52, 0.38, 0.20, 0.28, 0.48, 0.02, 0.00], [0.28, 0.34, 0.34, 0.34, 0.14, 0.46, 0.00, 0.00]]
]

# --- Data Reshaping for Heatmap ---
def reshape_data(data_blocks):
    """Reshapes the data from a list of lists into a 2D array for the heatmap."""
    # Transpose so that models are rows and modes/tasks are columns
    reshaped = np.array(data_blocks).transpose(2, 0, 1) # (models, task_groups, modes)
    # Concatenate along the task_group axis to create a single wide matrix
    return reshaped.reshape(len(models), -1) # (models, task_groups * modes)

p1_data = reshape_data(P1_blocks)
pr_data = reshape_data(Pr_blocks)
all_data = [("P@1 (Success Rate)", p1_data), ("Precision (Pr)", pr_data)]

# --- Plotting ---
plt.style.use('seaborn-v0_8-whitegrid')
fig, axes = plt.subplots(1, 2, figsize=(20, 8), sharey=True)

for i, (metric_name, data) in enumerate(all_data):
    ax = axes[i]
    im = ax.imshow(data, cmap="viridis", aspect='auto', vmin=0, vmax=1)

    # --- Formatting and Labels ---
    ax.set_title(metric_name, fontsize=16, weight='bold', pad=20)
    ax.set_yticks(np.arange(len(models)))
    ax.set_yticklabels(models, fontsize=11)
    
    # Hierarchical X-axis labels
    ax.set_xticks(np.arange(len(modes) * len(task_groups)))
    ax.set_xticklabels([mode for tg in task_groups for mode in modes], rotation=90, fontsize=10)

    # Add major group labels for task groups
    for j, tg in enumerate(task_groups):
        ax.text(j * len(modes) + len(modes)/2 - 0.5, -0.8, tg, ha='center', va='bottom', fontsize=12, weight='bold')

    # Add grid lines to separate modes
    ax.set_xticks(np.arange(data.shape[1]+1)-.5, minor=True)
    ax.grid(which="minor", color="w", linestyle='-', linewidth=2)
    ax.tick_params(which="minor", bottom=False, left=False)

    # Annotate each cell with its value
    for row in range(data.shape[0]):
        for col in range(data.shape[1]):
            val = data[row, col]
            text_color = "w" if val < 0.6 else "black"
            ax.text(col, row, f"{val:.2f}", ha="center", va="center", color=text_color, fontsize=9)

# --- Final Touches ---
fig.suptitle("Performance Heatmap Across Models, Modes, and Task Complexity", fontsize=20, y=1.08, weight='bold')
fig.colorbar(im, ax=axes.ravel().tolist(), orientation='vertical', fraction=0.02, pad=0.02, label='Score')
plt.tight_layout(rect=[0, 0, 1, 0.98])

# --- Save Figure ---
os.makedirs(OUTPUT_DIR, exist_ok=True)
filename = f"model_performance_heatmap.{'pdf' if SAVE_AS_PDF else 'png'}"
output_path = os.path.join(OUTPUT_DIR, filename)
plt.savefig(output_path, dpi=OUTPUT_DPI, bbox_inches='tight')

print(f"Heatmap saved as {output_path}")
plt.show()
