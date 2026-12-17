import json
import re
from nlp_engine import IntelligentSpellAndGrammarChecker


def word_tokens(text):
    return re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+|[^\w\s]", text)


def baseline_spell_check(checker, text):
    """Conventional dictionary + edit-distance baseline (no context, no phonetics, no proper noun rules)."""
    tokens = checker.tokenize_with_spans(text)
    out = [t["text"] for t in tokens]
    for i, t in enumerate(tokens):
        if not t["is_word"]:
            continue
        w = t["text"]
        if w.lower() not in checker.vocab:
            cands = [c for c in checker._edits1(w.lower()) if c in checker.vocab]
            if cands:
                best = max(cands, key=lambda c: checker.unigram_counts.get(c, 0))
                out[i] = checker.match_casing(w, best)
    res = []
    last = 0
    for i, t in enumerate(tokens):
        res.append(text[last:t["start"]])
        res.append(out[i])
        last = t["end"]
    res.append(text[last:])
    return "".join(res)


def evaluate_task_a(checker, dataset_path="datasets/task_a_eval.json"):
    with open(dataset_path, "r") as f:
        data = json.load(f)

    def score_system(predict_fn):
        tp = fp = fn = tn = 0
        exact_sentence_matches = 0
        unnecessary_edits = 0
        total_clean_tokens = 0

        for item in data:
            orig_toks = word_tokens(item["original"])
            exp_toks = word_tokens(item["expected"])
            pred_text = predict_fn(item["original"])
            pred_toks = word_tokens(pred_text)

            if pred_text.strip() == item["expected"].strip():
                exact_sentence_matches += 1

            for o, e, p in zip(orig_toks, exp_toks, pred_toks):
                needs_fix = (o != e)
                was_changed = (o != p)
                if needs_fix:
                    if was_changed and p == e:
                        tp += 1
                    elif was_changed and p != e:
                        fp += 1
                        fn += 1
                    else:
                        fn += 1
                else:
                    total_clean_tokens += 1
                    if was_changed:
                        fp += 1
                        unnecessary_edits += 1
                    else:
                        tn += 1

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        corr_acc = exact_sentence_matches / len(data)
        fcr = unnecessary_edits / total_clean_tokens if total_clean_tokens else 0.0
        return {
            "Precision": round(precision, 4),
            "Recall": round(recall, 4),
            "F1": round(f1, 4),
            "Correction_Accuracy": round(corr_acc, 4),
            "False_Correction_Rate": round(fcr, 4)
        }

    base_metrics = score_system(lambda s: baseline_spell_check(checker, s))
    prop_metrics = score_system(lambda s: checker.analyze(s, domain="general", check_grammar=False)["corrected_text"])

    print("\n=== TASK A EVALUATION (30 Sentences) ===")
    print("Baseline Dictionary + Edit-Distance :", base_metrics)
    print("Proposed Contextual + Phonetic Model:", prop_metrics)


def evaluate_task_b(checker, dataset_path="datasets/task_b_eval.json"):
    with open(dataset_path, "r") as f:
        data = json.load(f)

    # Collect all protected domain terms in dataset for terminology preservation calculation
    all_domain_terms = set()
    for d in checker.domain_lexicons.values():
        all_domain_terms |= d["terms"] | d["abbreviations"]

    def run_strategy(adaptive=False, threshold=0.55):
        exact_matches = 0
        unnecessary_edits = 0
        total_clean_tokens = 0
        domain_terms_total = 0
        domain_terms_preserved = 0
        semantic_preserved = 0

        for item in data:
            dom = item["domain"] if adaptive else "general"
            res = checker.analyze(
                item["original"],
                domain=dom,
                check_grammar=True,
                confidence_threshold=threshold
            )
            pred_text = res["corrected_text"]
            if pred_text.strip() == item["expected"].strip():
                exact_matches += 1

            orig_toks = word_tokens(item["original"])
            exp_toks = word_tokens(item["expected"])
            pred_toks = word_tokens(pred_text)

            meaning_altered = False
            for o, e, p in zip(orig_toks, exp_toks, pred_toks):
                if o == e:
                    total_clean_tokens += 1
                    if p != o:
                        unnecessary_edits += 1
                        meaning_altered = True
                else:
                    if p != e:
                        meaning_altered = True

                if o.lower() in all_domain_terms:
                    domain_terms_total += 1
                    if p.lower() == o.lower():
                        domain_terms_preserved += 1

            if not meaning_altered:
                semantic_preserved += 1

        return {
            "Correction_Accuracy": round(exact_matches / len(data), 4),
            "False_Correction_Rate": round(unnecessary_edits / max(total_clean_tokens, 1), 4),
            "Domain_Term_Preservation": round(domain_terms_preserved / max(domain_terms_total, 1), 4),
            "Semantic_Preservation": round(semantic_preserved / len(data), 4)
        }

    print("\n=== TASK B EVALUATION: STRATEGY 1 vs STRATEGY 2 (20 Sentences) ===")
    print("Strategy 1 (General-Purpose) :", run_strategy(adaptive=False, threshold=0.55))
    print("Strategy 2 (Domain-Adaptive) :", run_strategy(adaptive=True, threshold=0.55))

    print("\n=== TASK B CONFIDENCE THRESHOLD SENSITIVITY (Strategy 2) ===")
    for tau in [0.40, 0.55, 0.75]:
        print(f"Threshold tau={tau:.2f} ->", run_strategy(adaptive=True, threshold=tau))


if __name__ == "__main__":
    engine = IntelligentSpellAndGrammarChecker()
    evaluate_task_a(engine)
    evaluate_task_b(engine)
