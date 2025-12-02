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
task_groups = ["Simple", "Medium", "Hard"] # Simplified for labels

# P@1 (Success Rate) Data - Transposed and ready for aggregation
P1_blocks = np.array([
    [[0.70, 0.70, 0.70, 0.84, 0.84, 0.82, 0.60, 0.50], [0.90, 0.90, 1.00, 1.00, 1.00, 1.00, 0.60, 0.80], [0.98, 0.98, 1.00, 1.00, 1.00, 1.00, 0.62, 0.90], [0.90, 1.00, 0.98, 1.00, 1.00, 1.00, 0.78, 0.90], [0.90, 1.00, 0.98, 1.00, 1.00, 1.00, 0.80, 0.90]],
    [[0.10, 0.10, 0.08, 0.20, 0.10, 0.08, 0.10, 0.10], [0.12, 0.44, 0.60, 0.82, 0.54, 0.62, 0.10, 0.10], [0.16, 0.30, 0.56, 0.72, 0.50, 0.56, 0.10, 0.10], [0.26, 0.60, 0.90, 0.78, 0.72, 0.92, 0.14, 0.20], [0.28, 0.68, 0.90, 0.98, 0.72, 0.92, 0.10, 0.20]],
    [[0.00, 0.00, 0.02, 0.10, 0.04, 0.06, 0.00, 0.00], [0.16, 0.30, 0.38, 0.62, 0.38, 0.18, 0.00, 0.00], [0.04, 0.18, 0.34, 0.40, 0.32, 0.26, 0.00, 0.00], [0.38, 0.68, 0.74, 0.66, 0.64, 0.76, 0.12, 0.10], [0.46, 0.66, 0.74, 0.80, 0.66, 0.76, 0.00, 0.00]]
]).transpose(0, 2, 1)

# Pr (Precision) Data - Transposed and ready for aggregation
Pr_blocks = np.array([
    [[0.00, 0.46, 0.58, 0.64, 0.70, 0.62, 0.00, 0.00], [0.00, 0.76, 0.78, 0.70, 0.70, 0.70, 0.00, 0.30], [0.10, 0.74, 0.72, 0.70, 0.70, 0.70, 0.00, 0.00], [0.70, 0.90, 0.90, 1.00, 1.00, 1.00, 0.48, 0.60], [0.70, 0.90, 0.88, 1.00, 0.96, 1.00, 0.20, 0.70]],
    [[0.00, 0.06, 0.00, 0.00, 0.02, 0.00, 0.00, 0.00], [0.00, 0.00, 0.00, 0.00, 0.04, 0.02, 0.00, 0.10], [0.06, 0.00, 0.00, 0.00, 0.02, 0.00, 0.00, 0.10], [0.06, 0.30, 0.36, 0.46, 0.44, 0.62, 0.12, 0.20], [0.16, 0.24, 0.28, 0.52, 0.46, 0.64, 0.00, 0.10]],
    [[0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00], [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00], [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00], [0.26, 0.52, 0.38, 0.20, 0.28, 0.48, 0.02, 0.00], [0.28, 0.34, 0.34, 0.34, 0.14, 0.46, 0.00, 0.00]]
]).transpose(0, 2, 1)

# --- Aggregate Data: Average across all models ---
# Shape of original data: (task_groups, modes, models)
# We average over the last axis (models)
avg_p1 = np.mean(P1_blocks, axis=2)
avg_pr = np.mean(Pr_blocks, axis=2)

# --- Plotting ---
plt.style.use('seaborn-v0_8-whitegrid')
fig, ax = plt.subplots(figsize=(10, 8))

colors = {
    "ZeroCtx": "#ffb000",   # Amber
    "PCM": "#fe6100",     # Orange
    "PCM+RAG": "#dc267f", # Magenta
    r"PCO$_5$": "#785ef0", # Purple
    "PC": "#648fff"       # Blue
}

# Plot trajectories for each mode
for mode_idx, mode_name in enumerate(modes):
    x_vals = avg_pr[:, mode_idx]
    y_vals = avg_p1[:, mode_idx]
    
    # Plot the line connecting the points
    ax.plot(x_vals, y_vals, color=colors[mode_name], 
            marker='o', markersize=8, linestyle='-', linewidth=2,
            label=mode_name, alpha=0.9)
            
    # Add an arrow to show direction
    ax.arrow(x_vals[0], y_vals[0], x_vals[1]-x_vals[0], y_vals[1]-y_vals[0],
             color=colors[mode_name], head_width=0.02, length_includes_head=True)
    ax.arrow(x_vals[1], y_vals[1], x_vals[2]-x_vals[1], y_vals[2]-y_vals[1],
             color=colors[mode_name], head_width=0.02, length_includes_head=True)

    # Annotate the start point ("Simple")
    ax.text(x_vals[0] + 0.015, y_vals[0], 'Simple', fontsize=9, ha='left', va='center', color=colors[mode_name])
    
# --- Formatting ---
ax.set_title("Performance Trajectory by Mode (Averaged Across All Models)", fontsize=16, weight='bold', pad=20)
ax.set_xlabel("Average Precision (Pr)", fontsize=12)
ax.set_ylabel("Average P@1 (Success Rate)", fontsize=12)
ax.set_xlim(0, 1.05)
ax.set_ylim(0, 1.05)
ax.grid(True, which='both', linestyle='--', linewidth=0.5)
ax.set_aspect('equal', adjustable='box')
ax.legend(title="Modes", fontsize=11)

# --- Save Figure ---
os.makedirs(OUTPUT_DIR, exist_ok=True)
filename = f"model_performance_trajectory.{'pdf' if SAVE_AS_PDF else 'png'}"
output_path = os.path.join(OUTPUT_DIR, filename)
plt.savefig(output_path, dpi=OUTPUT_DPI, bbox_inches='tight')

print(f"Trajectory plot saved as {output_path}")
plt.show()
