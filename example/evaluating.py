#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Performs a workflow similarity analysis and generates essential plots.
"""

import json
import os
from difflib import SequenceMatcher
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np


def ensure_directory_exists(path: str):
    """Creates a directory if it does not already exist."""
    os.makedirs(path, exist_ok=True)

def flatten_arguments(obj: Any, prefix: str = "") -> List[str]:
    """
    Recursively flattens a nested dictionary or list of arguments into a
    list of 'key=value' strings.
    """
    items = []
    if isinstance(obj, dict):
        for key in sorted(obj.keys()):
            items.extend(flatten_arguments(obj[key], f"{prefix}{key}."))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            items.extend(flatten_arguments(value, f"{prefix}{i}."))
    else:
        items.append(f"{prefix[:-1]}={obj}")
    return items


def tokenize_step_by_name(step: Dict[str, Any]) -> str:
    """Represents a workflow step by its function name only."""
    return step.get("name", "")

def tokenize_step_by_name_and_keys(step: Dict[str, Any]) -> str:
    """Represents a step by its name and the sorted keys of its arguments."""
    arguments = step.get("arguments", {})
    if isinstance(arguments, dict):
        flattened = flatten_arguments(arguments)
        keys = sorted(list(set(part.split('=')[0] for part in flattened)))
    else:
        keys = []
    return f"{step.get('name', '')}|{'|'.join(keys)}"

def tokenize_step_with_full_details(step: Dict[str, Any]) -> str:
    """Represents a step by its name and its full, sorted arguments (key=value)."""
    arguments = step.get("arguments", {})
    full_args_sorted = "|".join(sorted(flatten_arguments(arguments)))
    return f"{step.get('name', '')}|{full_args_sorted}"


def jaccard_similarity(list1: List[str], list2: List[str]) -> float:
    """Calculates the Jaccard similarity between two lists of tokens."""
    set1, set2 = set(list1), set(list2)
    intersection = len(set1.intersection(set2))
    union = len(set1.union(set2))
    return intersection / union if union != 0 else 0.0

def sequence_similarity(seq1: List[str], seq2: List[str]) -> float:
    """Calculates the sequence similarity ratio between two lists of tokens."""
    return SequenceMatcher(None, seq1, seq2).ratio()

def calculate_workflow_similarity(workflow1: List[Dict], workflow2: List[Dict],
                                  weights: Tuple[float, float, float, float] = (0.20, 0.35, 0.25, 0.20)) -> float:
    """
    Compute similarity between the groundtruth and the example workflow using a weighted mix of:
      - shared tools (0.20)
      - tool order (0.35)
      - argument keys (0.25)
      - full arguments (0.20)
    Returns a score in [0,1].
    """
    tokens1_name = [tokenize_step_by_name(s) for s in workflow1]
    tokens2_name = [tokenize_step_by_name(s) for s in workflow2]
    tokens1_name_keys = [tokenize_step_by_name_and_keys(s) for s in workflow1]
    tokens2_name_keys = [tokenize_step_by_name_and_keys(s) for s in workflow2]
    tokens1_full = [tokenize_step_with_full_details(s) for s in workflow1]
    tokens2_full = [tokenize_step_with_full_details(s) for s in workflow2]

    s_set = jaccard_similarity(tokens1_name, tokens2_name)
    s_seq_names = sequence_similarity(tokens1_name, tokens2_name)
    s_seq_name_keys = sequence_similarity(tokens1_name_keys, tokens2_name_keys)
    s_seq_full = sequence_similarity(tokens1_full, tokens2_full)

    w1, w2, w3, w4 = weights
    return (w1 * s_set + w2 * s_seq_names + w3 * s_seq_name_keys + w4 * s_seq_full)


def compute_similarity_matrix(
    ground_truth_workflows: List[Dict],
    pool_workflows: List[Dict]
) -> np.ndarray:
    """Computes the similarity matrix between ground truth and pool workflows."""
    num_gt = len(ground_truth_workflows)
    num_pool = len(pool_workflows)
    similarity_matrix = np.zeros((num_gt, num_pool))

    for i, gt_item in enumerate(ground_truth_workflows):
        gt_workflow = gt_item["workflow"]
        for j, pool_item in enumerate(pool_workflows):
            pool_workflow = pool_item["workflow"]
            similarity_matrix[i, j] = calculate_workflow_similarity(gt_workflow, pool_workflow)

    return similarity_matrix


def plot_similarity_histogram(similarity_matrix: np.ndarray, outdir: str):
    """Plots a histogram of the similarity scores."""
    plt.figure(figsize=(8, 5))
    plt.hist(similarity_matrix.flatten(), bins=40, edgecolor='black', alpha=0.7)
    plt.title("Distribution of Workflow Similarity Scores")
    plt.xlabel("Similarity Score")
    plt.ylabel("Frequency")
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.savefig(os.path.join(outdir, "similarity_histogram.png"),
                bbox_inches="tight", dpi=300)
    plt.close()

def plot_similarity_heatmap(similarity_matrix: np.ndarray, outdir: str):
    """Plots a heatmap of the similarity matrix."""
    plt.figure(figsize=(12, 10))
    plt.imshow(similarity_matrix, cmap='viridis', aspect='auto')
    plt.colorbar(label="Workflow Similarity Score")
    plt.title("Similarity Heatmap: Ground Truth vs. Candidate Pool")
    plt.xlabel("Candidate Pool Workflow Index")
    plt.ylabel("Ground Truth Workflow Index")
    plt.savefig(os.path.join(outdir, "similarity_heatmap.png"),
                bbox_inches="tight", dpi=300)
    plt.close()

def plot_best_match_curve(similarity_matrix: np.ndarray, outdir: str):
    """Plots the best similarity score for each ground truth workflow."""
    best_scores = similarity_matrix.max(axis=1)
    plt.figure(figsize=(12, 6))
    plt.plot(range(len(best_scores)), best_scores, marker='o', linestyle='-', color='b')
    plt.title("Best Match Similarity for Each Ground Truth Workflow")
    plt.xlabel("Ground Truth Workflow Index")
    plt.ylabel("Highest Similarity Score")
    plt.ylim(0, 1.05)
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.savefig(os.path.join(outdir, "best_match_curve.png"),
                bbox_inches="tight", dpi=300)
    plt.close()


def main():
    """Main function to run the workflow similarity analysis."""
    # --- Configuration ---
    ground_truth_file = 'ground_truth/ground_truth_workflow/merged.json'
    pool_file = 'example/_adding_more_noise/merged_with_extra_noise.json'
    output_directory = 'example/evaluated'
    # --- End of Configuration ---

    ensure_directory_exists(output_directory)

    with open(ground_truth_file, "r") as f:
        ground_truth = json.load(f)
    with open(pool_file, "r") as f:
        pool = json.load(f)

    # Compute similarity matrix
    similarity_matrix = compute_similarity_matrix(ground_truth, pool)

    # Generate and save the required plots
    plot_similarity_histogram(similarity_matrix, output_directory)
    plot_similarity_heatmap(similarity_matrix, output_directory)
    plot_best_match_curve(similarity_matrix, output_directory)

    print(f"Analysis complete. Plots saved to '{output_directory}'.")


if __name__ == "__main__":
    main()

