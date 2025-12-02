#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import seaborn as sns
from matplotlib.ticker import FuncFormatter, LogFormatter, FixedLocator
import warnings
from scipy.stats import norm

# --- Configuration ---
BASE_DIR = Path(__file__).resolve().parent.parent

# --- Output Configuration ---
OUTPUT_FORMAT = 'pdf'
PLOT_DPI = 600
BORDER_WIDTH = 0 # Linewidth for the encapsulating border

# --- Label Configuration ---
WORKFLOW_LABEL = "Annotated Expert Workflow Task Pair" # Use this to easily change the term across all plots.

# Control the confidence level for all plots here. Set to 0 to hide.
CONFIDENCE_LEVEL = 0.3 # (e.g., 0.90 for 90%, 0.95 for 95%, 0 to hide)

# --- FONT SIZE CONFIGURATION ---
# Adjust all plot font sizes from this central dictionary.
FONT_SIZES = {
    'title': 30,
    'label': 25,
    'tick': 25,
    'legend': 20,
    'legend_title': 20,
    'text': 20, # For text annotations on plots
}

# --- Mode and Model Definitions ---
MODE_MAP = {
    'm1':      {'count': 0,   'label': 'ZeroCtx'},
    'm2':      {'count': 0,   'label': 'PCM'},
    'm5':      {'count': 0,   'label': 'PCM+RAG'},
    'm4_k1':   {'count': 1,   'label': r'PC-O$_1$'},
    'm4_k2':   {'count': 2,   'label': r'PC-O$_2$'},
    'm4_k3':   {'count': 3,   'label': r'PC-O$_3$'},
    'm4':      {'count': 5,   'label': r'PC-O$_5$'},
    'm4_k8':   {'count': 8,   'label': r'PC-O$_8$'},
    'm4_k10':  {'count': 10,  'label': r'PC-O$_{10}$'},
    'm4_k20':  {'count': 20,  'label': r'PC-O$_{20}$'},
    'm3':      {'count': 100, 'label': 'PC'},
}


# MODIFIED: Added o4-mini and o3 with placeholder pricing.
MODEL_PRICING = {
    "gpt-4o-mini":  {"input": 0.15, "cached": 0.075, "output": 0.60},
    "gpt-4o":       {"input": 2.50, "cached": 1.25, "output": 10.00},
    "gpt-5-mini":   {"input": 0.25, "cached": 0.025,"output": 2.00},
    "gpt-5":        {"input": 1.25, "cached": 0.125,"output": 10.00},
    # ADDED: Placeholder pricing for new models. Please update with actual values.
    "o4-mini":      {"input": 0.15, "cached": 0.075, "output": 0.60},
    "o3":           {"input": 2.00, "cached": 1.00,  "output": 8.00},
}

# MODIFIED: Added o4-mini and o3 to the list of models to plot.
MODELS_TO_PLOT = ["gpt-4o-mini", "gpt-4o", "gpt-5-mini", "gpt-5", "o4-mini", "o3"]


IBM_COLORS = ["#648FFF", "#785EF0", "#DC267F", "#FE6100", "#FFB000", "#009E73", "#00A6D6", "#F0E442", "#999999"]

# MODIFIED: Added styles for the new models.
MODEL_STYLES = {
    "gpt-4o-mini": {"color": IBM_COLORS[0], "marker": "o", "label": "GPT-4o-mini"},
    "gpt-4o":      {"color": IBM_COLORS[1], "marker": "s", "label": "GPT-4o"},
    "gpt-5-mini":  {"color": IBM_COLORS[2], "marker": "D", "label": "GPT-5-mini"},
    "gpt-5":       {"color": IBM_COLORS[3], "marker": "^", "label": "GPT-5"},
    "o4-mini":     {"color": IBM_COLORS[4], "marker": "X", "label": "o4-mini"},
    "o3":          {"color": IBM_COLORS[5], "marker": "P", "label": "o3"},
}

def calculate_cost(row: pd.Series) -> float:
    model_name = row.get('model')
    prices = MODEL_PRICING.get(model_name)
    if not prices: return 0.0

    prompt_tokens = row.get('prompt_tokens', 0)
    cached_tokens = row.get('cached_tokens', 0)
    completion_tokens = row.get('completion_tokens', 0)
    non_cached_prompt = max(0, prompt_tokens - cached_tokens)

    return (
        (non_cached_prompt * prices['input'] / 1_000_000) +
        (cached_tokens * prices['cached'] / 1_000_000) +
        (completion_tokens * prices['output'] / 1_000_000)
    )

def process_all_data(df: pd.DataFrame) -> pd.DataFrame:
    # ADDED: Normalize 'm4_k5' to 'm4' to treat them as the same mode.
    df['mode'] = df['mode'].replace('m4_k5', 'm4')
    
    df_filtered = df[df['model'].isin(MODELS_TO_PLOT) & df['mode'].isin(MODE_MAP.keys())].copy()
    if df_filtered.empty: return pd.DataFrame()

    df_filtered['cost'] = df_filtered.apply(calculate_cost, axis=1)
    df_filtered['workflow_count'] = df_filtered['mode'].map(lambda m: MODE_MAP[m]['count'])
    df_filtered['accuracy'] = df_filtered['success'] * df_filtered['precision']
    df_filtered['total_tokens'] = df_filtered['prompt_tokens'] + df_filtered['completion_tokens']

    agg_df = df_filtered.groupby(['model', 'mode', 'workflow_count']).agg(
        avg_accuracy=('accuracy', 'mean'),
        accuracy_sem=('accuracy', 'sem'),
        avg_cost=('cost', 'mean'),
        avg_total_tokens=('total_tokens', 'mean'),
        success_rate=('success', 'mean')
    ).reset_index()

    if CONFIDENCE_LEVEL > 0 and CONFIDENCE_LEVEL < 1:
        z_score = norm.ppf(1 - (1 - CONFIDENCE_LEVEL) / 2)
        agg_df['ci_lower'] = agg_df['avg_accuracy'] - z_score * agg_df['accuracy_sem']
        agg_df['ci_upper'] = agg_df['avg_accuracy'] + z_score * agg_df['accuracy_sem']
    else:
        agg_df['ci_lower'] = agg_df['avg_accuracy']
        agg_df['ci_upper'] = agg_df['avg_accuracy']
    
    agg_df['tokens_per_success'] = agg_df.apply(
        lambda r: r['avg_total_tokens'] / r['success_rate'] if r['success_rate'] > 0 else float('nan'),
        axis=1
    )

    agg_df['label'] = agg_df['mode'].map(lambda m: MODE_MAP[m]['label'])
    agg_df['model_label'] = agg_df['model'].map(lambda m: MODEL_STYLES[m]['label'])
    agg_df['order'] = agg_df['mode'].map(lambda m: MODE_MAP[m]['count'])
    
    model_order = MODELS_TO_PLOT
    label_order = [MODEL_STYLES[m]['label'] for m in model_order]
    agg_df['model'] = pd.Categorical(agg_df['model'], categories=model_order, ordered=True)
    agg_df['model_label'] = pd.Categorical(agg_df['model_label'], categories=label_order, ordered=True)
    
    agg_df = agg_df.sort_values(['model', 'workflow_count']).reset_index(drop=True)
    
    print(f"\n--- Aggregated Data for All Models (with {int(CONFIDENCE_LEVEL*100)}% CI) ---")
    print(agg_df.to_string())
    print("-" * 40)
    return agg_df

def setup_plot_style():
    plt.style.use('seaborn-v0_8-whitegrid')
    plt.rcParams.update({
        'font.family': 'monospace',
        'font.monospace': ['TeX Gyre Cursor', 'Courier New', 'Courier'],
        'pdf.fonttype': 42,
        'ps.fonttype': 42,
        'axes.labelweight': 'bold',
        'axes.titleweight': 'bold',
        'axes.edgecolor': 'black', 'axes.linewidth': 1.8, 'grid.color': '.8',
        'legend.frameon': True, 'legend.shadow': False,
        'legend.facecolor': 'white', 'legend.edgecolor': 'gray',
        'font.weight': 'bold',
    })

def plot_accuracy_vs_workflows(data: pd.DataFrame, save_path: Path, args):
    fig, ax = plt.subplots(figsize=(14, 8))

    for model_name in MODELS_TO_PLOT:
        model_data = data[data['model'] == model_name].sort_values('workflow_count')
        if model_data.empty: continue
        style = MODEL_STYLES[model_name]
        
        ax.plot(model_data['workflow_count'], model_data['avg_accuracy'],
                marker=style['marker'], markersize=14, linewidth=4,
                color=style['color'], label=style['label'])
        
        if CONFIDENCE_LEVEL > 0:
            ax.fill_between(model_data['workflow_count'], model_data['ci_lower'], model_data['ci_upper'],
                            color=style['color'], alpha=0.1)

    ax.set_title(f'Accuracy against Number\nof {WORKFLOW_LABEL}', fontsize=FONT_SIZES['title'], pad=25, fontweight='bold')
    ax.set_xlabel(f'Number of \n {WORKFLOW_LABEL}', fontsize=FONT_SIZES['label'], labelpad=15, fontweight='bold')
    ax.set_ylabel('Average Accuracy (pass@1 × Pr)', fontsize=FONT_SIZES['label'], labelpad=15, fontweight='bold')
    
    ax.set_xscale('symlog')
    unique_counts = sorted(data['workflow_count'].unique())
    ax.set_xticks(unique_counts)
    ax.set_xticklabels(unique_counts, fontsize=FONT_SIZES['tick'], fontweight='bold')
    
    min_y_val = data['ci_lower'].min()
    max_y_val = data['ci_upper'].max()
    y_padding = (max_y_val - min_y_val) * 0.1
    ax.set_ylim(max(0, min_y_val - y_padding), min(1, max_y_val + y_padding))
    
    ax.yaxis.set_major_formatter(FuncFormatter('{:.0%}'.format))
    ax.tick_params(axis='y', labelsize=FONT_SIZES['tick'])
    ax.legend(title='Model', fontsize=FONT_SIZES['legend']*0.9, title_fontsize=FONT_SIZES['legend_title']*0.9, 
              loc='upper left', ncol=2)
    
    fig.tight_layout()
    
    if args.border_style == 'outer':
        fig.patches.extend([patches.Rectangle((0,0), 1, 1,
                                              transform=fig.transFigure,
                                              fill=False,
                                              edgecolor='black',
                                              linewidth=BORDER_WIDTH,
                                              clip_on=False)])

    plt.savefig(save_path, format=OUTPUT_FORMAT, dpi=PLOT_DPI)
    print(f"✅ Plot 1 (Accuracy vs Workflows) saved to: {save_path}")
    plt.close(fig)

def plot_cost_vs_accuracy(data: pd.DataFrame, save_path: Path, args):
    fig, ax = plt.subplots(figsize=(14, 9))

    for model_name in MODELS_TO_PLOT:
        model_data = data[data['model'] == model_name]
        if model_data.empty: continue
        style = MODEL_STYLES[model_name]
        
        y_error = (model_data['avg_accuracy'] - model_data['ci_lower']) if CONFIDENCE_LEVEL > 0 else None
        
        ax.errorbar(x='avg_cost', y='avg_accuracy', yerr=y_error, data=model_data,
                    marker=style['marker'], markersize=14, linewidth=4, capsize=6,
                    color=style['color'], label=style['label'], linestyle='-')

        for _, point in model_data.iterrows():
            ax.text(point['avg_cost'] * 1.15, point['avg_accuracy'], point['label'], 
                    fontsize=FONT_SIZES['text'], va='center', color=style['color'], fontweight='bold')

    ax.set_title('Cost against Accuracy Trade-off', fontsize=FONT_SIZES['title'], pad=25, fontweight='bold')
    ax.set_xlabel('Average Cost per Query ($) — Log Scale', fontsize=FONT_SIZES['label'], labelpad=15, fontweight='bold')
    ax.set_ylabel('Average Accuracy (Success × Precision)', fontsize=FONT_SIZES['label'], labelpad=15, fontweight='bold')
    
    ax.set_xscale('log')
    ax.xaxis.set_major_formatter(FuncFormatter('${:,.4f}'.format))
    ax.yaxis.set_major_formatter(FuncFormatter('{:.0%}'.format))
    ax.tick_params(axis='x', labelsize=FONT_SIZES['tick'], which='both')
    ax.tick_params(axis='y', labelsize=FONT_SIZES['tick'])

    min_y_val = data['ci_lower'].min()
    max_y_val = data['ci_upper'].max()
    y_padding = (max_y_val - min_y_val) * 0.1
    ax.set_ylim(max(0, min_y_val - y_padding), min(1, max_y_val + y_padding))

    ax.legend(title='Model', fontsize=FONT_SIZES['legend'], title_fontsize=FONT_SIZES['legend_title'])
    
    fig.tight_layout()
    
    if args.border_style == 'outer':
        fig.patches.extend([patches.Rectangle((0,0), 1, 1,
                                              transform=fig.transFigure,
                                              fill=False,
                                              edgecolor='black',
                                              linewidth=BORDER_WIDTH,
                                              clip_on=False)])

    plt.savefig(save_path, format=OUTPUT_FORMAT, dpi=PLOT_DPI)
    print(f"✅ Plot 2 (Cost vs Accuracy) saved to: {save_path}")
    plt.close(fig)

def set_consistent_log_ticks(ax, ticks=[4, 6, 10, 20, 40, 100]):
    ax.set_yscale('log')
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: '{:g}'.format(y)))


def create_plot_by_mode(data: pd.DataFrame, save_path: Path, args):
    fig, ax = plt.subplots(figsize=(16, 9))
    plot_data = data.sort_values(['order', 'model']).copy()
    
    plot_data['TPS_scaled'] = plot_data['tokens_per_success'] / 1e4
    color_palette = {style['label']: style['color'] for model, style in MODEL_STYLES.items()}

    sns.barplot(data=plot_data, x='label', y='TPS_scaled', hue='model_label',
                palette=color_palette, edgecolor='black', ax=ax)

    ax.set_title('Average Tokens per pass@1 by Mode', fontsize=FONT_SIZES['title'], pad=25, fontweight='bold')
    ax.set_xlabel('Evaluation Mode', fontsize=FONT_SIZES['label'], labelpad=15, fontweight='bold')
    ax.set_ylabel(r'Average Tokens per pass@1 $\times 10^4$', 
                  fontsize=FONT_SIZES['label'], labelpad=15, fontweight='bold')

    set_consistent_log_ticks(ax, ticks=[4, 6, 10, 20, 40])

    ax.tick_params(axis='y', labelsize=FONT_SIZES['tick'])
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor", fontweight='bold', fontsize=FONT_SIZES['tick'])
    plt.setp(ax.get_yticklabels(), fontweight='bold', fontsize=FONT_SIZES['tick'])

    legend = ax.legend(title='Model', fontsize=FONT_SIZES['legend'], title_fontsize=FONT_SIZES['legend_title'], loc='upper left', bbox_to_anchor=(1.05, 1))
    plt.setp(legend.get_texts(), fontweight='bold')
    plt.setp(legend.get_title(), fontweight='bold')
    
    fig.tight_layout()
    
    if args.border_style == 'outer':
        fig.patches.extend([patches.Rectangle((0,0), 1, 1,
                                              transform=fig.transFigure,
                                              fill=False,
                                              edgecolor='black',
                                              linewidth=BORDER_WIDTH,
                                              clip_on=False)])
    
    plt.savefig(save_path, bbox_inches='tight', format=OUTPUT_FORMAT, dpi=PLOT_DPI)
    print(f"✅ Plot 3 (Tokens by Mode) saved to: {save_path}")
    plt.close(fig)

def create_plot_by_model(data: pd.DataFrame, save_path: Path, args):
    fig, ax = plt.subplots(figsize=(16, 9))
    plot_data = data.copy()
    hue_order = plot_data.sort_values('order')['label'].unique()

    plot_data['TPS_scaled'] = plot_data['tokens_per_success'] / 1e3

    sns.barplot(data=plot_data, x='model_label', y='TPS_scaled', hue='label',
                palette=IBM_COLORS, edgecolor='black', ax=ax, hue_order=hue_order)

    ax.set_title('Average Tokens per pass@1 by Model', fontsize=FONT_SIZES['title']*1.2, pad=25, fontweight='bold')
    ax.set_xlabel('Model', fontsize=FONT_SIZES['label']*1.2, labelpad=15, fontweight='bold')
    ax.set_ylabel('Average Tokens per pass@1\nTk/P@1 (K)', 
                  fontsize=FONT_SIZES['label']*1.2, labelpad=15, fontweight='bold')

    # MODIFIED: Adjusted ticks to match the new 1e3 data scale
    set_consistent_log_ticks(ax, ticks=[40, 60, 100, 200, 400])

    ax.tick_params(axis='x', labelsize=FONT_SIZES['tick'])
    plt.setp(ax.get_xticklabels(), fontweight='bold', fontsize=FONT_SIZES['tick']*0.95)
    plt.setp(ax.get_yticklabels(), fontweight='bold', fontsize=FONT_SIZES['tick'])
    
    legend = ax.legend(title='Mode', fontsize=FONT_SIZES['legend']*1.2, title_fontsize=FONT_SIZES['legend_title']*1.2, bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.setp(legend.get_texts(), fontweight='bold')
    plt.setp(legend.get_title(), fontweight='bold')
    
    fig.tight_layout()
    
    if args.border_style == 'outer':
        fig.patches.extend([patches.Rectangle((0,0), 1, 1,
                                              transform=fig.transFigure,
                                              fill=False,
                                              edgecolor='black',
                                              linewidth=BORDER_WIDTH,
                                              clip_on=False)])
    
    plt.savefig(save_path, bbox_inches='tight', format=OUTPUT_FORMAT, dpi=PLOT_DPI)
    print(f"✅ Plot 4 (Tokens by Model) saved to: {save_path}")
    plt.close(fig)

def main():
    warnings.simplefilter(action='ignore', category=FutureWarning)
    setup_plot_style()

    parser = argparse.ArgumentParser(description="Generate plots from evaluator results.")
    parser.add_argument("--input_csv", type=Path, default=BASE_DIR / "output/evaluation/per_run_results.csv")
    parser.add_argument("--save_dir", type=Path, default=BASE_DIR / "output/evaluation")
    parser.add_argument("--border_style", type=str, choices=['inner', 'outer'], default='outer', 
                        help="Set plot border: 'inner' for axis box, 'outer' for encapsulating box.")
    args = parser.parse_args()

    if not args.input_csv.exists():
        print(f"❌ Error: Input CSV file not found at '{args.input_csv}'"); sys.exit(1)

    args.save_dir.mkdir(parents=True, exist_ok=True)

    try:
        raw_df = pd.read_csv(args.input_csv)
        processed_data = process_all_data(raw_df)

        if processed_data.empty:
            print("⚠️ Warning: No data found for specified models and modes. Cannot generate plots.")
            return
        
        plot_paths = {
            "accuracy_vs_workflows": args.save_dir / f"accuracy_vs_workflows_combined.{OUTPUT_FORMAT}",
            "cost_vs_accuracy": args.save_dir / f"cost_vs_accuracy_combined.{OUTPUT_FORMAT}",
            "tokens_by_mode": args.save_dir / f"tokens_per_success_by_mode.{OUTPUT_FORMAT}",
            "tokens_by_model": args.save_dir / f"tokens_per_success_by_model.{OUTPUT_FORMAT}"
        }

        plot_accuracy_vs_workflows(processed_data, plot_paths["accuracy_vs_workflows"], args)
        plot_cost_vs_accuracy(processed_data, plot_paths["cost_vs_accuracy"], args)
        create_plot_by_mode(processed_data, plot_paths["tokens_by_mode"], args)
        create_plot_by_model(processed_data, plot_paths["tokens_by_model"], args)

    except Exception as e:
        print(f"An unexpected error occurred: {e}"); sys.exit(1)

if __name__ == "__main__":
    main()

