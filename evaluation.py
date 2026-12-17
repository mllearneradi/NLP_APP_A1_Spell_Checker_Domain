import csv
import json
import os
import re
from domain_adaptation import (
    identify_domains, find_protected_spans, apply_domain_protection
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE_DIR, "data", "task_a_evaluation_dataset.json")
TASKBDATA = os.path.join(BASE_DIR, "data", "task_b_evaluation_dataset.json")
RESULTS_DIR = os.path.join(BASE_DIR, "results")


def overlap(a, b):
    """Return True when two character spans overlap."""
    return max(a["start"], b["start"]) < min(a["end"], b["end"])


def evaluate(checker, dataset, name, task):
    tp = fp = fn = 0
    correct_corrections = 0
    gold_correct_tokens = 0
    false_corrections = 0
    rows = []

    for sample in dataset:
        text = sample["text"]
        
        if task == 'A':
            gold = sample["errors"]

        if task == 'B' and name == 'strategy1':
            gold = sample["baseline_errors"]

        if task == 'B' and name == 'strategy2':
            gold = sample["adaptive_errors"]

        matches = list(re.finditer(r'\b[a-zA-Z]+\b', text))
        words = [m.group() for m in matches]
        
        if ( name =='baseline' or name =="proposed" or name == 'strategy1') :
            predicted = checker(text)
        elif task=='B' and name == 'strategy2':
            requested_domain = "auto"
            detected_domains = identify_domains(text, requested_domain)
            protected_spans = find_protected_spans(text, detected_domains)
            predicted = checker(text)
            predicted = apply_domain_protection(predicted, protected_spans)

        # Gold token spans are labelled; other alphabetic tokens are correct.
        token_spans = [
            (m.start(), m.end())
            for m in re.finditer(r"\b[a-zA-Z]+\b", text)
        ]
        gold_spans = {
            (e["start"], e["end"]) for e in gold
        }
        gold_correct_tokens += sum(
            1 for span in token_spans if span not in gold_spans
        )

        matched_gold = set()

        for prediction in predicted:
            match_idx = None

            for gold_idx, gold_error in enumerate(gold):
                if (
                    gold_idx not in matched_gold
                    and overlap(prediction, gold_error)
                ):
                    match_idx = gold_idx
                    break

            if match_idx is None:
                fp += 1
                false_corrections += 1
                continue

            matched_gold.add(match_idx)
            tp += 1

            candidates = prediction.get("candidates", [])
            chosen = candidates[0]["word"] if candidates else None
            if (
                chosen
                and chosen.lower()
                == gold[match_idx]["correction"].lower()
            ):
                correct_corrections += 1

        fn += len(gold) - len(matched_gold)

        rows.append({
            "task":task,
            "sentence_id": sample["id"],
            "approach": name,
            "gold_errors": len(gold),
            "predicted_errors": len(predicted),
            "true_positives": len(matched_gold),
            "false_positives": len(predicted) - len(matched_gold),
            "false_negatives": len(gold) - len(matched_gold)
        })

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    correction_accuracy = correct_corrections / tp if tp else 0.0
    false_correction_rate = (
        false_corrections / gold_correct_tokens
        if gold_correct_tokens else 0.0
    )

    summary = {
        "approach": name,
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "correction_accuracy": round(correction_accuracy, 4),
        "false_correction_rate": round(false_correction_rate, 4),
        "correct_corrections": correct_corrections
    }

    return summary, rows


def run_evaluation(baseline, proposed, checker):
    """Run baseline and proposed checkers and save JSON/CSV reports."""
    if not os.path.exists(DATA):
        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATA}"
        )

    with open(DATA, encoding="utf-8") as file:
        dataset = json.load(file)


    summaries = []
    detail_rows = []

    for task, checker, name in (
        ('A', baseline, "baseline"),
        ('A', proposed, "proposed")
    ):
        summary, rows = evaluate(checker, dataset, name, task)
        summaries.append(summary)
        detail_rows.extend(rows)

    detail_rows, summary_path, csv_path = DetailedRows(summaries, detail_rows, "A")
    return summaries, detail_rows, summary_path, csv_path

def run_evaluation_adaptive(baseline, proposed, checker):
    """Run baseline and proposed checkers and save JSON/CSV reports."""
    if not os.path.exists(TASKBDATA):
        raise FileNotFoundError(
            f"Evaluation dataset not found: {TASKBDATA}"
        )

    with open(TASKBDATA, encoding="utf-8") as file:
        dataset = json.load(file)


    summaries = []
    detail_rows = []

    for task, checker, name in (
        ('B', proposed, "strategy1"),
        ('B', proposed, "strategy2")
    ):
        summary, rows = evaluate(checker, dataset, name, task)
        summaries.append(summary)
        detail_rows.extend(rows)

    detail_rows, summary_path, csv_path = DetailedRows(summaries, detail_rows, "B")
    return summaries, detail_rows, summary_path, csv_path


def DetailedRows(summaries, detail_rows, tasktype):
    merged_rows = {}

    for row in detail_rows:
        sid = row["sentence_id"]

        if sid not in merged_rows:
            merged_rows[sid] = {
            "sentence_id": sid,
            "gold_errors": row["gold_errors"]
            }

        approach = row["approach"]
        merged_rows[sid][f"{approach}_predicted_errors"] = row["predicted_errors"]
        merged_rows[sid][f"{approach}_true_positives"] = row["true_positives"]
        merged_rows[sid][f"{approach}_false_positives"] = row["false_positives"]
        merged_rows[sid][f"{approach}_false_negatives"] = row["false_negatives"]

    # Replace original detail_rows
    detail_rows = list(merged_rows.values())

    os.makedirs(RESULTS_DIR, exist_ok=True)

    if tasktype == 'A':
        summary_path1 = "results/task_a_evaluation_summary.json" 
        csv_path1 = "results/task_a_evaluation_results.csv" 
        summary_path = os.path.join(
            RESULTS_DIR, "task_a_evaluation_summary.json"
        )
        csv_path = os.path.join(
            RESULTS_DIR, "task_a_evaluation_results.csv"
        )
    elif tasktype == 'B':
        summary_path1 = "results/task_b_evaluation_summary.json"
        csv_path1 = "results/task_b_evaluation_results.csv"
        summary_path = os.path.join(
                    RESULTS_DIR, "task_b_evaluation_summary.json"
                )
        csv_path = os.path.join(
                    RESULTS_DIR, "task_b_evaluation_results.csv"
                )

    with open(summary_path, "w", encoding="utf-8") as file:
        json.dump(summaries, file, indent=2)

    if detail_rows:
        with open(
            csv_path, "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=detail_rows[0].keys()
            )
            writer.writeheader()
            writer.writerows(detail_rows)   

    return detail_rows, summary_path1, csv_path1