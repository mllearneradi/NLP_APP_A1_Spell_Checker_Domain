"""Optional Flask blueprint for Group 62. Not a replacement for the existing app.
Copy domain_spell/ and this example into the Task A repo, install Flask if needed,
and register domain_spell_bp. Keep existing Task A routes and grammar module.
"""
from flask import Blueprint, request, jsonify
from domain_spell import correct_text

domain_spell_bp=Blueprint("domain_spell",__name__)

@domain_spell_bp.post("/api/domain-spell")
def analyze_domain_spell():
    payload=request.get_json(silent=True)
    if not isinstance(payload,dict):
        return jsonify(error="Expected a JSON object"),400
    text=payload.get("text")
    if not isinstance(text,str) or len(text)>20000:
        return jsonify(error="text must be a string with at most 20000 characters"),400
    try:
        threshold=float(payload.get("threshold",.70))
        return jsonify(correct_text(text,domain=payload.get("domain","auto"),strategy=payload.get("strategy","adaptive"),threshold=threshold))
    except (TypeError,ValueError):
        return jsonify(error="Invalid domain, strategy, or threshold"),400

# In existing Task A app.py:
# from integration_example import domain_spell_bp
# app.register_blueprint(domain_spell_bp)
