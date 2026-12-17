from flask import Flask, render_template, request, jsonify
import re

from spell_checker import SpellChecker
from evaluation import run_evaluation
from evaluation import run_evaluation_adaptive
from domain_adaptation import (
    identify_domains, find_protected_spans, apply_domain_protection
)

import urllib.request
import os
url = "https://norvig.com/big.txt"
filename = "big.txt"

DOMAIN1='Healthcare and clinical communication'
DOMAIN2='Software Engineering and technical documentation'

if not os.path.exists(filename):
    urllib.request.urlretrieve(url, filename)
print("JavaScript path:",
      os.path.abspath("static/script.js"))
print("JavaScript size:",
      os.path.getsize("static/script.js"))

app = Flask(__name__)

# Initialize your existing spelling checker
checker = SpellChecker(dictionary_file='big.txt')

def analyze_text_baseline(text):

    # Extract words while preserving their character positions
    matches = list(re.finditer(r'\b[a-zA-Z]+\b', text))
    words = [m.group() for m in matches]
    issues = []

    for idx, match in enumerate(matches):

        word = match.group()
        prev_word = words[idx - 1] if idx > 0 else None
        next_word = words[idx + 1] if idx < len(words) - 1 else None

        candidates = []
        error_type = None

        # 1. Non-word spelling error
        if not checker.is_valid_word(word):
            candidates = []
            error_type = "Non-word error"
            results = checker.get_non_word_candidates(
                word,
                prev_word,
                next_word
            )

            for candidate, combined, spelling, context in results:

                candidates.append({
                    "word":candidate, 
                    "combined_score": combined,
                    "spelling_score": spelling, 
                    "context_score": context
                });

            issues.append({
                    "index": idx,
                    "start": match.start(),
                    "end":match.end(),
                    "original":word,
                    "type": error_type,
                    "candidates": candidates
                })
    return issues

def analyze_text_proposed(text):

    # Extract words while preserving their character positions
    matches = list(re.finditer(r'\b[a-zA-Z]+\b', text))
    words = [m.group() for m in matches]
    issues = []

    # Find real-word errors
    real_errors = checker.get_real_word_error_candidates(words)

    real_error_map = {
        error["index"]: error
        for error in real_errors
    }

    for idx, match in enumerate(matches):

        word = match.group()
        prev_word = words[idx - 1] if idx > 0 else None
        next_word = words[idx + 1] if idx < len(words) - 1 else None

        candidates = []
        error_type = None

        # 1. Non-word spelling error
        if not checker.is_valid_word(word):
            candidates = []
            error_type = "Non-word error"
            results = checker.get_non_word_candidates(
                word,
                prev_word,
                next_word
            )

            for candidate, combined, spelling, context in results:

                candidates.append({
                    "word":candidate, 
                    "combined_score": combined,
                    "spelling_score": spelling, 
                    "context_score": context
                });

            issues.append({
                    "index": idx,
                    "start": match.start(),
                    "end":match.end(),
                    "original":word,
                    "type": error_type,
                    "candidates": candidates
                })

        # 2. Real-word spelling error
        elif idx in real_error_map:
            candidates = []
            error = real_error_map[idx]

            candidates = error["candidates"]

            error_type = "Real-word error"

            if candidates:

                issues.append({
                "index": idx,
                "start": match.start(),
                "end": match.end(),
                "original": word,
                "type": error_type,
                "candidates": candidates
            })
    return issues


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/check", methods=["POST"])
def check_text():

    data = request.get_json()
    approach = data.get("approach", "proposed")
    issues = []

    original_text = data.get("text", "")

    requested_domain = data.get("domain", "auto")
    detected_domains = identify_domains(original_text, requested_domain)
    protected_spans = find_protected_spans(original_text, detected_domains)

    if not original_text.strip():
        return jsonify({"error": "Please enter some text."}), 400
    if approach == "baseline":
        issues = analyze_text_baseline(original_text)
    elif approach == "proposed":
        issues = analyze_text_proposed(original_text)
    elif approach == "strategy1":
        issues = analyze_text_proposed(original_text)
    elif approach == "strategy2":
        issues = analyze_text_proposed(original_text)
        issues = apply_domain_protection(issues, protected_spans)

    print("\n========== SPELL CHECK ==========")
    print("Original Text:")
    print(original_text)

    print("\nDetected Errors:")

    for issue in issues:
        print(
            issue["original"],
            "->",
            [c["word"] for c in issue["candidates"]]
        )

    print("=================================\n")

    return jsonify({
        "original_text": original_text,
        "issues": issues
    })


@app.route("/api/apply", methods=["POST"])
def apply_corrections():

    data = request.get_json()

    original_text = data.get("original_text", "")
    corrections = data.get("corrections", [])

    # Apply replacements from right to left
    # This prevents character offsets from shifting
    corrections.sort(
        key=lambda x: x["start"],
        reverse=True
    )

    corrected_text = original_text

    for correction in corrections:

        start = correction["start"]
        end = correction["end"]
        replacement = correction["replacement"]

        corrected_text = (
            corrected_text[:start]
            + replacement
            + corrected_text[end:]
        )

    print("\n========== CORRECTION RESULT ==========")
    print("Original Text:")
    print(original_text)

    print("\nCorrected Text:")
    print(corrected_text)

    print("=======================================\n")

    return jsonify({
        "original_text": original_text,
        "corrected_text": corrected_text
    })

@app.route("/evaluate", methods=["POST"])
def evaluate_spell_checkers():
    try:
        summaries, detail_rows, summary_path, csv_path = run_evaluation(analyze_text_baseline, analyze_text_proposed, checker)
        return render_template(
            "index.html",
            evaluation_summaries=summaries,
            evaluation_details=detail_rows,
            summary_path=summary_path,
            csv_path=csv_path
        )

    except Exception as exc:
        app.logger.exception("Spell-checker evaluation failed")
        return render_template(
            "index.html",
            evaluation_error=str(exc)
        ), 500

@app.route("/evaluate_taskb", methods=["POST"])
def evaluate_spell_checkers_taskb():
    try:
        summaries, detail_rows, summary_path, csv_path = run_evaluation_adaptive(analyze_text_baseline, analyze_text_proposed, checker)
        return render_template(
            "index.html",
            evaluation_summaries=summaries,
            evaluation_details=detail_rows,
            taskb=True,
            domain_1=DOMAIN1,
            domain_2=DOMAIN2,
            summary_path = summary_path,
            csv_path = csv_path
        )

    except Exception as exc:
        app.logger.exception("Spell-checker evaluation failed")
        return render_template(
            "index.html",
            evaluation_error=str(exc)
        ), 500

if __name__ == "__main__":
    app.run(debug=True)