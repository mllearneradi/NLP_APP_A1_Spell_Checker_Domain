"""Lightweight domain identification and terminology protection for Task B.

Strategy 1: use the general-purpose Task A spelling checker + LanguageTool.
Strategy 2: use the same components, but protect recognized domain terms from
spelling and grammar suggestions. No domain-specific model is trained.
"""
from __future__ import annotations

import re
from typing import Iterable

# Small, transparent seed lexicons. Extend only with terms justified by the
# chosen domains and keep evaluation examples separate from tuning examples.
DOMAIN_TERMS = {
    "healthcare": {
        "patient", "pt", "sob", "bp", "hr", "npo", "cbc", "bmp",
        "ecg", "ekg", "iv", "im", "prn", "stat", "diagnosis",
        "hypertension", "amoxicillin", "warfarin", "mg", "ml", "mmhg",
        "benign", "malignancy", "lesion", "culture", "incubation",
        "e. coli", "shortness of breath", "chest pain", "complete blood count",
        "blood pressure", "heart rate", "nothing by mouth"
    },
    "software_engineering": {
        "api", "http", "https", "404", "endpoint", "git", "commit",
        "branch", "dependency", "dependencies", "virtual environment",
        "cache", "nullable", "none", "oom", "container", "production",
        "bug", "server", "database", "json", "sql", "python", "flask",
        "runtime", "code review", "culture", "pull request", "http status"
    }
}

DOMAIN_KEYWORDS = {
    "healthcare": {
        "patient", "nurse", "clinical", "dose", "medication", "symptom",
        "diagnosis", "blood", "hospital", "prescribed", "warfarin", "cbc",
        "incubation", "ecoli", "malignancy", "hypertension", "npo"
    },
    "software_engineering": {
        "api", "server", "endpoint", "developer", "code", "commit",
        "branch", "software", "database", "container", "dependency", "bug",
        "code", "review", "runtime", "cache", "nullable", "oom", "flask"
    }
}


def identify_domains(text: str, requested_domain: str = "auto") -> list[str]:
    """Return selected domain(s); auto mode uses simple keyword evidence.

    If both domains have evidence, return both. If neither has enough evidence,
    return an empty list rather than guessing.
    """
    valid = set(DOMAIN_TERMS)
    if requested_domain in valid:
        return [requested_domain]
    if requested_domain == "both":
        return sorted(valid)

    tokens = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
    scores = {
        domain: len(tokens.intersection(keywords))
        for domain, keywords in DOMAIN_KEYWORDS.items()
    }
    max_score = max(scores.values(), default=0)
    if max_score == 0:
        return []
    return [domain for domain, score in scores.items() if score == max_score and score > 0]


def find_protected_spans(text: str, domains: Iterable[str]) -> list[tuple[int, int, str]]:
    """Find case-insensitive whole-term spans, preferring longer terms."""
    terms = set()
    for domain in domains:
        terms.update(DOMAIN_TERMS.get(domain, set()))

    found = []
    occupied = []
    for term in sorted(terms, key=len, reverse=True):
        pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            span = (match.start(), match.end())
            if any(span[0] < end and start < span[1] for start, end in occupied):
                continue
            occupied.append(span)
            found.append((span[0], span[1], match.group()))
    return sorted(found)


def overlaps_protected(issue: dict, protected_spans: list[tuple[int, int, str]]) -> bool:
    """True only when the complete issue span is contained in a protected term.

    This avoids suppressing a grammar issue that merely touches a term, while
    preventing the term itself from being changed.
    """
    start, end = issue["start"], issue["end"]
    return any(p_start <= start and end <= p_end
               for p_start, p_end, _ in protected_spans)


def apply_domain_protection(issues: list[dict], protected_spans: list[tuple[int, int, str]]) -> list[dict]:
    """Remove suggestions that would modify a protected term."""
    kept = []
    for issue in issues:
        if overlaps_protected(issue, protected_spans):
            continue
        issue = dict(issue)
        issue["domain_adaptation"] = "unprotected"
        kept.append(issue)
    return kept
