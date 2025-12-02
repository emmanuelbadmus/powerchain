import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import matplotlib.font_manager
import os

# --- Configuration ---
SAVE_AS_PDF = True  # Set to True to save as PDF, False for PNG
OUTPUT_DPI = 300     # Set the DPI for the output image
OUTPUT_DIR = 'output/evaluation' # Directory to save the output file

# --- Data Setup ---
# (Using the data you provided)
models = ["GPT-4o m", "GPT-4o", "GPT-5 m", "GPT-5", "o4 m", "o3", "Qwen2.5 7B", "Qwen3 8B"]
modes = ["ZeroCtx", "PCM", "PCM+RAG", r"PCO$_5$", "PC"]
task_groups = ["Simple Tasks (Tasks 1–10)", "Medium Tasks (Tasks 11–20)", "Hard Tasks (Tasks 21–30)"]

# P@1 (Success Rate) Data
P1_blocks = [
    # Tasks 1-10
    [[0.70, 0.70, 0.70, 0.84, 0.84, 0.82, 0.60, 0.50],
     [0.90, 0.90, 1.00, 1.00, 1.00, 1.00, 0.60, 0.80],
     [0.98, 0.98, 1.00, 1.00, 1.00, 1.00, 0.62, 0.90],
     [0.90, 1.00, 0.98, 1.00, 1.00, 1.00, 0.78, 0.90],
     [0.90, 1.00, 0.98, 1.00, 1.00, 1.00, 0.80, 0.90]],
    # Tasks 11-20
    [[0.10, 0.10, 0.08, 0.20, 0.10, 0.08, 0.10, 0.10],
     [0.12, 0.44, 0.60, 0.82, 0.54, 0.62, 0.10, 0.10],
     [0.16, 0.30, 0.56, 0.72, 0.50, 0.56, 0.10, 0.10],
     [0.26, 0.60, 0.90, 0.78, 0.72, 0.92, 0.14, 0.20],
     [0.28, 0.68, 0.90, 0.98, 0.72, 0.92, 0.10, 0.20]],
    # Tasks 21-30
    [[0.00, 0.00, 0.02, 0.10, 0.04, 0.06, 0.00, 0.00],
     [0.16, 0.30, 0.38, 0.62, 0.38, 0.18, 0.00, 0.00],
     [0.04, 0.18, 0.34, 0.40, 0.32, 0.26, 0.00, 0.00],
     [0.38, 0.68, 0.74, 0.66, 0.64, 0.76, 0.12, 0.10],
     [0.46, 0.66, 0.74, 0.80, 0.66, 0.76, 0.00, 0.00]]
]

# Pr (Precision) Data
Pr_blocks = [
    # Tasks 1-10
    [[0.00, 0.46, 0.58, 0.64, 0.70, 0.62, 0.00, 0.00],
     [0.00, 0.76, 0.78, 0.70, 0.70, 0.70, 0.00, 0.30],
     [0.10, 0.74, 0.72, 0.70, 0.70, 0.70, 0.00, 0.00],
     [0.70, 0.90, 0.90, 1.00, 1.00, 1.00, 0.48, 0.60],
     [0.70, 0.90, 0.88, 1.00, 0.96, 1.00, 0.20, 0.70]],
    # Tasks 11-20
    [[0.00, 0.06, 0.00, 0.00, 0.02, 0.00, 0.00, 0.00],
     [0.00, 0.00, 0.00, 0.00, 0.04, 0.02, 0.00, 0.10],
     [0.06, 0.00, 0.00, 0.00, 0.02, 0.00, 0.00, 0.10],
     [0.06, 0.30, 0.36, 0.46, 0.44, 0.62, 0.12, 0.20],
     [0.16, 0.24, 0.28, 0.52, 0.46, 0.64, 0.00, 0.10]],
    # Tasks 21-30
    [[0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],
     [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],
     [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],
     [0.26, 0.52, 0.38, 0.20, 0.28, 0.48, 0.02, 0.00],
     [0.28, 0.34, 0.34, 0.34, 0.14, 0.46, 0.00, 0.00]]
]

# --- Plotting ---
# Set a professional style and attempt to use IBM's font if available
try:
    plt.rcParams['font.family'] = 'IBM Plex Sans'
    plt.style.use('seaborn-v0_8-ticks')
except:
    plt.rcParams['font.family'] = 'sans-serif'
    plt.style.use('seaborn-v0_8-whitegrid')


fig, axes = plt.subplots(3, 2, figsize=(15, 12), sharex=True, sharey=True)

# User-specified color palette for high contrast and accessibility
colors = {
    "ZeroCtx": "#ffb000",   # Amber
    "PCM": "#fe6100",     # Orange
    "PCM+RAG": "#dc267f", # Magenta
    r"PCO$_5$": "#785ef0", # Purple
    "PC": "#648fff"       # Blue
}


x = np.arange(len(models))
width = 0.15  # Width of the bars

all_metrics = [("P@1 (Success Rate)", P1_blocks), ("Precision (Pr)", Pr_blocks)]

for col, (metric_name, data_blocks) in enumerate(all_metrics):
    for row, tg in enumerate(task_groups):
        ax = axes[row, col]
        
        # Calculate positions for each group of bars
        for i, mode in enumerate(modes):
            offset = width * (i - len(modes)/2 + 0.5)
            rects = ax.bar(x + offset, data_blocks[row][i], width, label=mode, color=colors[mode], edgecolor='white', linewidth=0.5)

        # Formatting
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("Score", fontsize=12)
        ax.tick_params(axis='y', labelsize=10)
        
        # Set titles for the top row only
        if row == 0:
            ax.set_title(metric_name, fontsize=16, pad=20, weight='bold')

        # Add row labels on the right side
        if col == 1:
            ax.text(1.02, 0.5, tg, transform=ax.transAxes, fontsize=14,
                    va='center', rotation=-90, weight='bold')

        # Set x-ticks and labels for the bottom row only
        if row == len(task_groups) - 1:
            ax.set_xticks(x)
            ax.set_xticklabels(models, rotation=45, ha="right", fontsize=11)
        else:
            ax.set_xticklabels([])
            
        # Add a subtle separator for proprietary vs. open-source models
        ax.axvline(x=5.5, color='grey', linestyle='--', linewidth=0.8, alpha=0.7)


# --- Final Touches ---
# Create a single legend at the top
handles, labels = axes[0,0].get_legend_handles_labels()
fig.legend(handles, labels, loc='upper center', bbox_to_anchor=(0.5, 1.0), ncol=len(modes), fontsize=12, frameon=False)

# Overall title
fig.suptitle("Model Performance vs. Task Complexity and Context Mode", fontsize=20, y=1.05, weight='bold')

plt.tight_layout(rect=[0, 0, 1, 0.96]) # Adjust layout to make space for suptitle and legend
plt.subplots_adjust(hspace=0.1, wspace=0.15) # Adjust spacing between plots

# Add explanatory text for model separation
fig.text(0.78, 0.04, 'Open-Source Models', ha='center', va='center', fontsize=10, color='dimgray')
fig.text(0.35, 0.04, 'Proprietary Models', ha='center', va='center', fontsize=10, color='dimgray')


# Create the output directory if it doesn't exist
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Save the figure based on the configuration flags
if SAVE_AS_PDF:
    filename = "model_performance_comparison.pdf"
    output_path = os.path.join(OUTPUT_DIR, filename)
    plt.savefig(output_path, dpi=OUTPUT_DPI, bbox_inches='tight')
else:
    filename = "model_performance_comparison.png"
    output_path = os.path.join(OUTPUT_DIR, filename)
    plt.savefig(output_path, dpi=OUTPUT_DPI, bbox_inches='tight')

print(f"Plot saved as {output_path}")
# plt.show()

