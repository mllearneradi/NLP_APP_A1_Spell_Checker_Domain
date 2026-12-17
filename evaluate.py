"""Run standalone spelling-only evaluation; metrics are not combined Task B grammar results."""
import csv
import json
from pathlib import Path
from collections import defaultdict
from domain_spell.engine import TOKEN
from domain_spell import DomainSpellChecker

ROOT=Path(__file__).parent
DATA=json.loads((ROOT/"datasets/heldout.json").read_text())
THRESHOLDS=(0.55,0.70,0.85)

def tokens(text):
    return [m.group().lower() for m in TOKEN.finditer(text)]

def evaluate(checker, strategy, threshold):
    rows=[]
    for item in DATA:
        original, expected=item["original"],item["expected_spelling"]
        result=checker.analyze(original,item["domain"],strategy,threshold)
        generated=result["corrected"]
        src,gold,pred=map(tokens,[original,expected,generated])
        assert len(src)==len(gold)==len(pred), "Dataset expects token-preserving replacements"
        errors=[i for i in range(len(src)) if src[i]!=gold[i]]
        false=[i for i in range(len(src)) if src[i]==gold[i] and pred[i]!=src[i]]
        modified=[i for i in range(len(src)) if pred[i]!=src[i]]
        term_indices=[i for i,w in enumerate(src) if w in [t.lower() for t in item["valid_domain_terms"]] and w==gold[i]]
        assert set(t.lower() for t in item["valid_domain_terms"]) <= set(src)
        anchors=item["meaning_anchors"]
        anchor_ok=all(pred.count(t.lower())>=gold.count(t.lower())>0 for t in anchors)
        rows.append({**item,"strategy":strategy,"threshold":threshold,"generated":generated,
            "unnecessary_modifications":"; ".join(f"{src[i]} -> {pred[i]}" for i in false),
            "wrong_replacements":"; ".join(f"{src[i]} -> {pred[i]} (expected {gold[i]})" for i in errors if pred[i]!=gold[i]),
            "error_tokens":len(errors),"corrected_error_tokens":sum(pred[i]==gold[i] for i in errors),
            "correct_input_tokens":len(src)-len(errors),"false_changes":len(false),
            "attempted_changes":len(modified),"protected_terms":len(term_indices),
            "preserved_terms":sum(pred[i]==src[i] for i in term_indices),
            "anchor_proxy_pass":int(anchor_ok),"exact_sentence":int(generated==expected)})
    return rows

def summarize(rows):
    def total(k): return sum(r[k] for r in rows)
    def ratio(n,d): return round(100*n/d,2) if d else None
    return {"sentences":len(rows),"error_tokens":total("error_tokens"),"corrected_error_tokens":total("corrected_error_tokens"),
        "correction_accuracy_pct":ratio(total("corrected_error_tokens"),total("error_tokens")),
        "false_changes":total("false_changes"),"correct_input_tokens":total("correct_input_tokens"),
        "false_correction_rate_pct":ratio(total("false_changes"),total("correct_input_tokens")),
        "domain_term_preservation_pct":ratio(total("preserved_terms"),total("protected_terms")),
        "preserved_terms":total("preserved_terms"),"protected_terms":total("protected_terms"),
        "anchor_proxy_pct":ratio(total("anchor_proxy_pass"),len(rows)),
        "exact_sentence_pct":ratio(total("exact_sentence"),len(rows))}
def main():
    checker=DomainSpellChecker()
    allrows=[]; summaries=[]
    for strategy in ("general","adaptive"):
        for threshold in THRESHOLDS:
            rows=evaluate(checker,strategy,threshold); allrows+=rows
            for domain in ("all","healthcare","software"):
                part=[r for r in rows if domain=="all" or r["domain"]==domain]
                summaries.append({"strategy":strategy,"threshold":threshold,"domain":domain,**summarize(part)})
    out=ROOT/"results"; out.mkdir(exist_ok=True)
    for name,rows in [("predictions",allrows),("metrics",summaries)]:
        with (out/f"{name}.csv").open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(rows)
    (out/"metrics.json").write_text(json.dumps(summaries,indent=2)+"\n")
    failures=[r for r in allrows if r["strategy"]=="adaptive" and r["threshold"]==.70 and not r["exact_sentence"]]
    (out/"failures.json").write_text(json.dumps(failures,indent=2)+"\n")
    for summary in summaries:
        if summary["domain"]=="all": print(summary)
    print("\nAdaptive default failures:")
    for r in failures: print(r["id"],r["original"],"=>",r["generated"],"EXPECTED:",r["expected_spelling"])
if __name__=="__main__": main()
