#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path
import pandas as pd
import math

BASE_DIR = Path(__file__).resolve().parent.parent

MODE_NAMES = {"m1": "ZeroCtx", "m2": "\\PCM", "m3": "\\PC", "m5": "\\PCM+RAG"}
PREFERRED_MODE_ORDER = ["m1", "m2", "m5", "m4_k1", "m4_k2", "m4_k3", "m4","m4_k5", "m4_k8", "m4_k10","m4_k20", "m3"]

# --- Model pretty names and sorting order ---
OPENAI_PRETTY = {
    "gpt-4o-mini": "GPT-4o m",
    "o4-mini": "o4 m",
    "gpt-4o": "GPT-4o",
    "gpt-5-mini": "GPT-5 m",
    "gpt-5": "GPT-5",
    "o3": "o3"
}
OPENAI_MODEL_ORDER = ["gpt-4o-mini", "gpt-4o", "gpt-5-mini", "gpt-5","o4-mini", "o3"]
OPENAI_MODEL_RANK = {m: i for i, m in enumerate(OPENAI_MODEL_ORDER)}

OLLAMA_PRETTY = {
    "qwen2-5-7b": "Qwen2.5 7B",
    "qwen3-8b": "Qwen3 8B",
}
OLLAMA_MODEL_ORDER = ["qwen2-5-7b", "qwen3-8b"]
OLLAMA_MODEL_RANK = {m: i for i, m in enumerate(OLLAMA_MODEL_ORDER)}

# --- Configuration Flags ---
PASS_AT_K_VALUES = [1,5]       # List of k values for pass@k calculations
HIDE_TC_S_COLUMN = True      # Set to True to hide the TC/S (Tool Calls per Success) column
HIDE_TK_S_COLUMN = False      # Set to True to hide the Tk/S (K) (Tokens per Success) column
HIDE_M1_MODE = True          # Set to True to hide m1 (ZeroCtx) mode
HIDE_M5_MODE = True          # Set to True to hide m5 (PCM+RAG) mode

# --- End of model definitions ---

def load_prompt_texts(path: Path) -> dict[int, str]:
    """Loads prompt texts from a file, one prompt per line."""
    if not path.exists():
        raise FileNotFoundError(f"Prompts file not found at: {path.resolve()}")
    prompts = {}
    with open(path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            prompts[i] = line.strip()
    return prompts

def pass_at_k(n: int, c: int, k: int) -> float | None:
    """Calculates the pass@k metric."""
    if n < k:
        return None
    if n == 0 or c < 0 or k < 1 or n < c:
        return 0.0
    if n - c < k:
        return 1.0
    try:
        return 1.0 - (math.comb(n - c, k) / math.comb(n, k))
    except (ValueError, ZeroDivisionError):
        return 1.0

def get_pretty_mode_name(mode: str) -> str:
    """Returns a LaTeX-friendly name for a given mode."""
    if mode == "m4":
        return "\\PCO$_{5}$"
    if mode in MODE_NAMES:
        return MODE_NAMES[mode]
    if mode.startswith("m4_k"):
        try:
            return f"\\PCO$_{{{int(mode.split('m4_k')[1])}}}$"
        except (ValueError, IndexError):
            pass
    return mode.replace('_', '\\_')

def pretty_model(client: str, model: str) -> str:
    """Returns a display-friendly name for a given model."""
    if client == "openai":
        return OPENAI_PRETTY.get(model, model)
    if client == "anthropic" and model.startswith("claude-3-5-sonnet"):
        return "Claude-3.5-Sonnet"
    if client == "ollama":
        return OLLAMA_PRETTY.get(model, f"ollama-{model}")
    return f"{client}-{model}"

def fmt_val(v) -> str:
    """Formats a value for the LaTeX table."""
    if pd.isna(v):
        return "--"
    try:
        val = float(v)
        return f"{val:.2f}" if 0 <= val <= 1 else f"{int(round(val))}"
    except (ValueError, TypeError):
        return "--"

def fmt_token_val(v) -> str:
    """Formats the token value to one decimal place for the LaTeX table."""
    if pd.isna(v):
        return "--"
    try:
        val = float(v)
        return f"{val:.1f}"
    except (ValueError, TypeError):
        return "--"

def key_sort_models(keys: list) -> list:
    """Sorts model keys, prioritizing OpenAI models, then Ollama models."""
    def rank(key):
        client, model = key.split(":", 1)
        if client == "openai":
            return (0, OPENAI_MODEL_RANK.get(model, 999))
        if client == "ollama":
            return (1, OLLAMA_MODEL_RANK.get(model, 999))
        return (2, key)
    return sorted(keys, key=rank)

def sort_modes_dynamically(discovered_modes: list, preferred_order: list) -> list:
    """Sorts modes based on a preferred order, with unknown modes appended alphabetically."""
    known = [m for m in preferred_order if m in discovered_modes]
    unknown = sorted([m for m in discovered_modes if m not in preferred_order])
    return known + unknown

def load_and_aggregate_data(path: Path, pass_k_values: list[int], models_to_include: list[str] | None = None) -> pd.DataFrame:
    """
    Loads and aggregates data for individual prompts, task ranges, and an overall summary.
    """
    if not path.exists(): raise FileNotFoundError(f"Input file not found: {path.resolve()}")
    df = pd.read_csv(path)
    
    df['mode'] = df['mode'].replace('m4_k5', 'm4')

    if models_to_include:
        df = df[df['model'].str.strip().isin(models_to_include)]
        if df.empty:
            print(f"[warn] Models {models_to_include} not found.", file=sys.stderr)
            return pd.DataFrame()

    df['prompt_id'] = pd.to_numeric(df['prompt_id'], errors='coerce')
    df.dropna(subset=['prompt_id', 'mode', 'client', 'model'], inplace=True)
    df['prompt_id'] = df['prompt_id'].astype(int)

    df['tool_calls'] = pd.to_numeric(df['tool_calls'], errors='coerce').fillna(0)
    df['prompt_tokens'] = pd.to_numeric(df['prompt_tokens'], errors='coerce').fillna(0)
    df['completion_tokens'] = pd.to_numeric(df['completion_tokens'], errors='coerce').fillna(0)

    per_prompt_agg = df.groupby(['prompt_id', 'mode', 'client', 'model']).agg(
        success_count=('success', 'sum'), runs=('success', 'count'), precision_count=('precision', 'sum')
    ).reset_index()

    df_success = df[df['success'] == 1].copy()
    df_success['total_tokens'] = df_success['prompt_tokens'] + df_success['completion_tokens']
    success_agg = df_success.groupby(['prompt_id', 'mode', 'client', 'model']).agg(
        total_tool_calls_on_success=('tool_calls', 'sum'),
        total_tokens_on_success=('total_tokens', 'sum')
    ).reset_index()
    
    per_prompt_agg = pd.merge(per_prompt_agg, success_agg, on=['prompt_id', 'mode', 'client', 'model'], how='left')
    per_prompt_agg['avg_calls_per_success'] = per_prompt_agg['total_tool_calls_on_success'] / per_prompt_agg['success_count']
    per_prompt_agg['avg_tokens_per_success'] = (per_prompt_agg['total_tokens_on_success'] / per_prompt_agg['success_count']) / 1000.0

    pass_k_calcs = {f'pass@{k}': per_prompt_agg.apply(lambda r: pass_at_k(r['runs'], r['success_count'], k), axis=1) for k in pass_k_values}
    per_prompt_agg = per_prompt_agg.assign(
        precision_rate=per_prompt_agg['precision_count'] / per_prompt_agg['runs'],
        **pass_k_calcs
    )
    
    agg_metrics = {f'pass@{k}': 'mean' for k in pass_k_values}
    agg_metrics.update({
        'precision_rate': 'mean',
        'avg_calls_per_success': 'mean',
        'avg_tokens_per_success': 'mean'
    })

    data_for_summaries = per_prompt_agg.copy()
    data_for_summaries['prompt_id'] = pd.to_numeric(data_for_summaries['prompt_id'])
    
    all_summaries = []
    prompt_ranges = {
        "Tasks 1-10": (1, 10),
        "Tasks 11-20": (11, 20),
        "Tasks 21-30": (21, 30),
    }
    for label, (start, end) in prompt_ranges.items():
        range_data = data_for_summaries[data_for_summaries['prompt_id'].between(start, end, inclusive='both')]
        if not range_data.empty:
            summary = range_data.groupby(['mode', 'client', 'model']).agg(agg_metrics).reset_index()
            summary['prompt_id'] = label
            all_summaries.append(summary)

    overall_agg = data_for_summaries.groupby(['mode', 'client', 'model']).agg(agg_metrics).reset_index()
    overall_agg['prompt_id'] = 'ALL'
    all_summaries.append(overall_agg)

    final_cols = ['prompt_id', 'mode', 'client', 'model', 'precision_rate'] + \
                 [f'pass@{k}' for k in pass_k_values] + \
                 ['avg_calls_per_success', 'avg_tokens_per_success']
    
    return pd.concat([per_prompt_agg[final_cols]] + [s[final_cols] for s in all_summaries], ignore_index=True)


def _table_from_disp(disp: pd.DataFrame, caption_core: str, modes_to_display: list, pass_k_values: list[int]) -> str:
    """Core function to build a LaTeX table from a DataFrame slice."""
    header_metrics = [f"P@{k}" for k in pass_k_values] + ["Pr"]
    if not HIDE_TC_S_COLUMN:
        header_metrics.append("TC/S")
    if not HIDE_TK_S_COLUMN:
        header_metrics.append("Tk/S (K)")
    num_metrics = len(header_metrics)

    data = {f"{r.client}:{r.model}": {} for _, r in disp.iterrows()}
    for _, r in disp.iterrows():
        data[f"{r.client}:{r.model}"][r["mode"]] = r.to_dict()

    colspec = "l|" + "|".join(["c" * num_metrics] * len(modes_to_display))
    header_metrics_row = " & ".join(header_metrics * len(modes_to_display))
    header_modes = " & ".join([
        f"\\multicolumn{{{num_metrics}}}{{{'c|' if i < len(modes_to_display) - 1 else 'c'}}}{{\\textbf{{{get_pretty_mode_name(m)}}}}}"
        for i, m in enumerate(modes_to_display)
    ])

    body_rows = []
    for key in key_sort_models(list(data.keys())):
        client, model = key.split(":", 1)
        cells = []
        for m in modes_to_display:
            r = data.get(key, {}).get(m, {})
            for k in pass_k_values:
                cells.append(fmt_val(r.get(f"pass@{k}")))
            cells.append(fmt_val(r.get("precision_rate")))
            if not HIDE_TC_S_COLUMN:
                cells.append(fmt_val(r.get("avg_calls_per_success")))
            if not HIDE_TK_S_COLUMN:
                cells.append(fmt_token_val(r.get("avg_tokens_per_success")))
        body_rows.append(f"{pretty_model(client, model)} & {' & '.join(cells)} \\\\")

    return rf"""\begin{{table}}[H]
\centering\footnotesize\setlength{{\tabcolsep}}{{4pt}}\renewcommand{{\arraystretch}}{{1.05}}
{caption_core}
\resizebox{{\linewidth}}{{!}}{{
\begin{{tabular}}{{@{{}}{colspec}@{{}}}}
\toprule
\multirow{{2}}{{*}}{{\textbf{{Model}}}} & {header_modes} \\
\cmidrule{{2-{len(modes_to_display) * num_metrics + 1}}}
 & {header_metrics_row} \\
\midrule
""" + "\n".join(body_rows) + r"""
\bottomrule
\end{tabular}
}
\end{table}"""

def build_tex_for_prompt(df: pd.DataFrame, pid: int, modes_to_display: list, pass_k_values: list[int], prompt_texts: dict) -> str | None:
    prompt_txt = prompt_texts.get(pid, f"Prompt {pid} text missing.").strip()
    safe_prompt_txt = prompt_txt.replace('%', '\\%').replace('&', '\\&')
    caption = f"\\caption{{$q_{{{pid}}}$: \\textit{{{safe_prompt_txt}}}}}"
    disp_data = df[df["prompt_id"] == pid]
    if disp_data.empty: return None
    return _table_from_disp(disp_data, caption, modes_to_display, pass_k_values)

def build_summary_tex(df: pd.DataFrame, prompt_id_filter: str, caption_text: str, modes_to_display: list, pass_k_values: list[int]) -> str | None:
    """Builds a LaTeX summary table for a specific slice of data identified by a string filter."""
    caption = f"\\caption{{{caption_text}}}"
    disp_data = df[df["prompt_id"] == prompt_id_filter]
    if disp_data.empty: return None
    return _table_from_disp(disp_data, caption, modes_to_display, pass_k_values)

def main():
    # --- Script configuration ---
    input_csv = BASE_DIR / "output/evaluation/per_run_results.csv"
    output_tex = BASE_DIR / "output/latex_tables/summary_table.tex"
    prompts_file = BASE_DIR / "30_queries.txt"
    models = None # e.g., ['o4-mini', 'qwen2-5-7b'] or None for all
    summary_only = False
    # --- End of configuration ---

    output_tex.parent.mkdir(parents=True, exist_ok=True)
    pass_k_values = sorted(PASS_AT_K_VALUES)
    
    prompt_texts = {}
    if not summary_only:
        try:
            prompt_texts = load_prompt_texts(prompts_file)
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr); sys.exit(1)

    try:
        agg_data = load_and_aggregate_data(input_csv, pass_k_values, models)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr); sys.exit(1)
    
    if agg_data.empty:
        print("No data available to generate tables.", file=sys.stderr); return

    discovered_modes = agg_data['mode'].unique().tolist()
    sorted_modes = sort_modes_dynamically(discovered_modes, PREFERRED_MODE_ORDER)
    
    # Filter modes based on the HIDE_M1_MODE and HIDE_M5_MODE flags
    modes_to_display = sorted_modes
    modes_to_hide = []
    if HIDE_M1_MODE:
        modes_to_hide.append('m1')
    if HIDE_M5_MODE:
        modes_to_hide.append('m5')
    
    if modes_to_hide:
        modes_to_display = [m for m in sorted_modes if m not in modes_to_hide]

    all_tables = []
    
    if not summary_only:
        num_prompts = len(prompt_texts)
        for pid in range(1, num_prompts + 1):
            tex_table = build_tex_for_prompt(agg_data, pid, modes_to_display, pass_k_values, prompt_texts)
            if tex_table:
                all_tables.append(tex_table)
            else:
                print(f"[warn] No data for prompt {pid:02d}, skipping table.")
    
    summary_definitions = {
        "Tasks 1-10": "Average performance over tasks 1-10.",
        "Tasks 11-20": "Average performance over tasks 11-20.",
        "Tasks 21-30": "Average performance over tasks 21-30.",
        "ALL": "Average performance over all prompts."
    }
    for prompt_id_filter, caption_text in summary_definitions.items():
        summary_table = build_summary_tex(agg_data, prompt_id_filter, caption_text, modes_to_display, pass_k_values)
        if summary_table:
            all_tables.append(summary_table)
        else:
            print(f"[warn] No data for summary '{prompt_id_filter}', skipping table.")

    if all_tables:
        separator = "\n\n% " + "-"*20 + "\n\n"
        output_tex.write_text(separator.join(all_tables), encoding="utf-8")
        print(f"\nSuccessfully generated {len(all_tables)} LaTeX tables.")
        print(f"Output saved to: {output_tex.resolve()}")
    else:
        print("No tables were generated. Check input data.")

if __name__ == "__main__":
    main()

