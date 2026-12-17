from flask import Flask, render_template, request, jsonify
from nlp_engine import IntelligentSpellAndGrammarChecker

app = Flask(__name__)
checker = IntelligentSpellAndGrammarChecker()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/check", methods=["POST"])
def check_text():
    data = request.get_json(force=True)
    text = data.get("text", "")
    domain = data.get("domain", "general")
    check_grammar = bool(data.get("check_grammar", False))
    threshold = float(data.get("confidence_threshold", 0.55))

    result = checker.analyze(
        text=text,
        domain=domain,
        check_grammar=check_grammar,
        confidence_threshold=threshold
    )

    # Display original and corrected text on the terminal
    print("\n" + "=" * 60)
    print(f"[DOMAIN: {domain.upper()} | GRAMMAR: {check_grammar} | THRESHOLD: {threshold}]")
    print(f"ORIGINAL TEXT : {result['original_text']}")
    print(f"CORRECTED TEXT: {result['corrected_text']}")
    print(f"ISSUES FOUND  : {len(result['issues'])}")
    for iss in result["issues"]:
        print(f"  - '{iss['original']}' -> '{iss['recommended']}' ({iss['error_type']}, conf={iss['confidence']})")
    print("=" * 60 + "\n")

    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
