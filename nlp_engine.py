import re
import math
from collections import Counter, defaultdict
import nltk
from nltk.corpus import words, brown
import jellyfish

# Ensure required corpora are loaded
for res in ['words', 'brown', 'punkt', 'punkt_tab', 'averaged_perceptron_tagger', 'averaged_perceptron_tagger_eng']:
    try:
        nltk.data.find(
            f'corpora/{res}' if res in ['words', 'brown']
            else f'tokenizers/{res}' if 'punkt' in res
            else f'taggers/{res}'
        )
    except LookupError:
        nltk.download(res, quiet=True)


class IntelligentSpellAndGrammarChecker:
    def __init__(self):
        # 1. Build base vocabulary & language model from Brown Corpus + NLTK Words
        brown_words = [w.lower() for w in brown.words() if re.match(r"^[a-z']+$", w.lower())]
        self.unigram_counts = Counter(brown_words)
        self.total_unigrams = sum(self.unigram_counts.values())

        self.vocab = set(w.lower() for w in words.words() if w.isalpha())
        self.vocab.update(self.unigram_counts.keys())

        # Bigram language model for contextual ranking
        self.bigram_counts = defaultdict(Counter)
        for w1, w2 in zip(brown_words[:-1], brown_words[1:]):
            self.bigram_counts[w1][w2] += 1

        # Precompute phonetic index (Metaphone) for fast phonetic candidate retrieval
        self.phonetic_index = defaultdict(list)
        for word in self.unigram_counts:
            if len(word) > 2:
                code = jellyfish.metaphone(word)
                self.phonetic_index[code].append(word)

        # Common real-word confusion sets
        self.confusion_sets = [
            {"their", "there", "they're"},
            {"affect", "effect"},
            {"then", "than"},
            {"form", "from"},
            {"accept", "except"},
            {"principal", "principle"},
            {"quiet", "quite"},
            {"loose", "lose"},
            {"weather", "whether"},
            {"complement", "compliment"},
            {"stationary", "stationery"},
            {"ensure", "insure"},
            {"dose", "does"},
            {"cache", "cash"}
        ]
        self.word_to_confusion = {}
        for group in self.confusion_sets:
            for w in group:
                self.word_to_confusion[w] = group

        # 2. Domain-Specific Lexicons & Boosted Priors (Task B)
        self.domain_lexicons = {
            "healthcare": {
                "terms": {
                    "tachycardia", "bradycardia", "dyspnea", "hypertension", "hypotension",
                    "metformin", "lisinopril", "atorvastatin", "amoxicillin", "ibuprofen",
                    "auscultation", "bilateral", "afebrile", "cyanosis", "edema", "ischemia",
                    "myocardial", "infarction", "erythema", "pruritus", "prophylaxis",
                    "prognosis", "contraindicated", "subcutaneous", "intravenous", "analgesic"
                },
                "abbreviations": {
                    "bp", "hr", "rr", "spo2", "ecg", "ekg", "cbc", "bmp", "mri", "ct",
                    "bid", "tid", "qid", "prn", "po", "iv", "im", "stat", "npo", "sob",
                    "htn", "dm", "cad", "copd", "uti", "dx", "rx", "hx", "tx", "sx", "mg", "mcg", "ml"
                },
                "boost_words": {"patient", "dose", "dosage", "chronic", "acute", "administered", "vitals", "clinical"}
            },
            "software": {
                "terms": {
                    "kubernetes", "docker", "microservice", "microservices", "middleware",
                    "asynchronous", "concurrency", "idempotent", "serialization", "deserialization",
                    "polymorphism", "encapsulation", "refactoring", "deprecation", "deprecated",
                    "latency", "throughput", "webhook", "payload", "endpoint", "endpoints",
                    "containerized", "orchestration", "repository", "linter", "tokenizer",
                    "embeddings", "hyperparameter", "overfitting", "backpropagation", "regex",
                    "mutability", "immutability", "singleton", "deadlock", "mutex", "semaphore"
                },
                "abbreviations": {
                    "api", "apis", "sdk", "cli", "gui", "ide", "ci", "cd", "cicd", "sql", "nosql",
                    "json", "xml", "yaml", "html", "css", "http", "https", "rest", "grpc", "graphql",
                    "cpu", "gpu", "ram", "ssd", "os", "vm", "vpc", "iam", "ssl", "tls", "jwt", "oauth",
                    "crud", "orm", "dom", "npm", "pip", "git", "pr", "qa", "uat", "sla", "ttl", "dns"
                },
                "boost_words": {"cache", "server", "client", "deploy", "deployed", "build", "compile", "thread", "null"}
            }
        }

    # --- Tokenization Helper ---
    def tokenize_with_spans(self, text):
        tokens = []
        for match in re.finditer(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+|[^\w\s]", text):
            tokens.append({
                "text": match.group(0),
                "start": match.start(),
                "end": match.end(),
                "is_word": bool(re.match(r"^[A-Za-z]+(?:'[A-Za-z]+)?$", match.group(0)))
            })
        return tokens

    # --- Domain & Proper Noun Protection ---
    def is_protected_token(self, token_text, index, tokens, domain="general"):
        lower = token_text.lower()

        # 1. All-caps short acronyms (e.g., NASA, CPU, ECG)
        if token_text.isupper() and 2 <= len(token_text) <= 6:
            return True

        # 2. Proper nouns: Capitalized word NOT at the start of a sentence
        is_sentence_start = (index == 0) or (tokens[index - 1]["text"] in {".", "!", "?"})
        if token_text[0].isupper() and not is_sentence_start and not token_text.isupper():
            return True

        # 3. Domain-specific protection (Task B)
        if domain in self.domain_lexicons:
            lex = self.domain_lexicons[domain]
            if lower in lex["terms"] or lower in lex["abbreviations"]:
                return True

        return False

    # --- Candidate Generation (Edits + Phonetics) ---
    def _edits1(self, word):
        letters = 'abcdefghijklmnopqrstuvwxyz'
        splits = [(word[:i], word[i:]) for i in range(len(word) + 1)]
        deletes = [L + R[1:] for L, R in splits if R]
        transposes = [L + R[1] + R[0] + R[2:] for L, R in splits if len(R) > 1]
        replaces = [L + c + R[1:] for L, R in splits if R for c in letters]
        inserts = [L + c + R for L, R in splits for c in letters]
        return set(deletes + transposes + replaces + inserts)

    def generate_candidates(self, word, domain="general"):
        lower = word.lower()
        candidates = set()

        # Edit distance 1
        e1 = self._edits1(lower)
        candidates.update(w for w in e1 if w in self.vocab)

        # Edit distance 2 (filtered to known frequent words for speed)
        if len(candidates) < 5:
            e2 = set(e2_w for e1_w in e1 for e2_w in self._edits1(e1_w))
            candidates.update(w for w in e2 if w in self.unigram_counts)

        # Phonetic candidates via Metaphone
        if len(lower) > 2:
            code = jellyfish.metaphone(lower)
            for pw in self.phonetic_index.get(code, []):
                if jellyfish.damerau_levenshtein_distance(lower, pw) <= 2:
                    candidates.add(pw)

        # Domain lexicon candidates
        if domain in self.domain_lexicons:
            domain_pool = self.domain_lexicons[domain]["terms"] | self.domain_lexicons[domain]["abbreviations"]
            for dw in domain_pool:
                if jellyfish.damerau_levenshtein_distance(lower, dw) <= 2:
                    candidates.add(dw)

        candidates.discard(lower)
        return list(candidates)

    # --- Contextual & Lexical Ranking ---
    def score_candidate(self, original, candidate, prev_word, next_word, domain="general"):
        orig_l = original.lower()
        cand_l = candidate.lower()

        # 1. Lexical similarity score (normalized Damerau-Levenshtein + Jaro-Winkler)
        dist = jellyfish.damerau_levenshtein_distance(orig_l, cand_l)
        max_len = max(len(orig_l), len(cand_l), 1)
        edit_sim = max(0.0, 1.0 - (dist / max_len))
        jw_sim = jellyfish.jaro_winkler_similarity(orig_l, cand_l)
        lexical_score = 0.6 * edit_sim + 0.4 * jw_sim

        # Phonetic bonus
        if len(orig_l) > 2 and jellyfish.metaphone(orig_l) == jellyfish.metaphone(cand_l):
            lexical_score = min(1.0, lexical_score + 0.1)

        # 2. Prior probability score (log-scaled unigram frequency)
        freq = self.unigram_counts.get(cand_l, 0.5)
        prior_score = math.log(freq + 1.0) / math.log(self.total_unigrams + 1.0)

        # Domain prior boost
        if domain in self.domain_lexicons:
            lex = self.domain_lexicons[domain]
            if cand_l in lex["terms"] or cand_l in lex["abbreviations"] or cand_l in lex["boost_words"]:
                prior_score = min(1.0, prior_score + 0.35)

        # 3. Contextual bigram score (left + right context with Laplace smoothing)
        v_size = len(self.vocab)
        left_prob = 0.0
        if prev_word:
            pw_l = prev_word.lower()
            pw_total = sum(self.bigram_counts[pw_l].values())
            left_prob = (self.bigram_counts[pw_l][cand_l] + 0.1) / (pw_total + 0.1 * v_size)

        right_prob = 0.0
        if next_word:
            nw_l = next_word.lower()
            cand_total = sum(self.bigram_counts[cand_l].values())
            right_prob = (self.bigram_counts[cand_l][nw_l] + 0.1) / (cand_total + 0.1 * v_size)

        # Normalize context probability into [0, 1]
        raw_ctx = (left_prob + right_prob) * 5000.0
        context_score = min(1.0, math.log(1.0 + raw_ctx) / 5.0)

        # Weighted combination
        final_score = (0.45 * lexical_score) + (0.25 * prior_score) + (0.30 * context_score)
        return round(final_score, 4)

    def match_casing(self, original, replacement):
        if original.isupper():
            return replacement.upper()
        if original and original[0].isupper():
            return replacement.capitalize()
        return replacement

    # --- Lightweight Grammar Checker (3 Categories) ---
    def check_grammar(self, tokens, domain="general"):
        """
        Supports 3 grammar error categories:
        1. Indefinite Article Agreement ('a' vs 'an')
        2. Subject-Verb Agreement (singular/plural pronoun + verb mismatch)
        3. Modal Verb Base Form ('will/can/should/must' + inflected verb)
        """
        grammar_issues = []
        word_indices = [i for i, t in enumerate(tokens) if t["is_word"]]

        vowels = {'a', 'e', 'i', 'o', 'u'}
        an_exceptions = {"hour", "honest", "honor", "heir"}
        a_exceptions = {"user", "university", "uniform", "unique", "unit", "one"}

        for pos_idx, tok_idx in enumerate(word_indices):
            tok = tokens[tok_idx]
            w_lower = tok["text"].lower()

            # Skip domain-specific telegraphic phrasing in clinical notes
            if domain == "healthcare" and pos_idx == 0 and w_lower in {"patient", "pt"}:
                continue

            # Rule 1: Article 'a' / 'an' agreement
            if w_lower in {"a", "an"} and pos_idx + 1 < len(word_indices):
                next_tok = tokens[word_indices[pos_idx + 1]]
                nw = next_tok["text"].lower()
                if domain in self.domain_lexicons and nw in self.domain_lexicons[domain]["abbreviations"]:
                    continue
                needs_an = (nw[0] in vowels and nw not in a_exceptions) or (nw in an_exceptions)
                if w_lower == "a" and needs_an:
                    grammar_issues.append({
                        "token_index": tok_idx,
                        "original": tok["text"],
                        "start": tok["start"],
                        "end": tok["end"],
                        "error_type": "grammar_article",
                        "reason": f"Use 'an' before vowel sound '{next_tok['text']}'.",
                        "candidates": [{"word": self.match_casing(tok["text"], "an"), "score": 0.92}],
                        "confidence": 0.92
                    })
                elif w_lower == "an" and not needs_an:
                    grammar_issues.append({
                        "token_index": tok_idx,
                        "original": tok["text"],
                        "start": tok["start"],
                        "end": tok["end"],
                        "error_type": "grammar_article",
                        "reason": f"Use 'a' before consonant sound '{next_tok['text']}'.",
                        "candidates": [{"word": self.match_casing(tok["text"], "a"), "score": 0.92}],
                        "confidence": 0.92
                    })

            # Rule 2: Subject-Verb Agreement
            if pos_idx + 1 < len(word_indices):
                next_tok = tokens[word_indices[pos_idx + 1]]
                nw = next_tok["text"].lower()
                sv_fixes = {
                    ("he", "are"): "is", ("she", "are"): "is", ("it", "are"): "is",
                    ("he", "were"): "was", ("she", "were"): "was", ("it", "were"): "was",
                    ("he", "have"): "has", ("she", "have"): "has", ("it", "have"): "has",
                    ("they", "is"): "are", ("we", "is"): "are", ("you", "is"): "are",
                    ("they", "was"): "were", ("we", "was"): "were", ("you", "was"): "were",
                    ("they", "has"): "have", ("we", "has"): "have", ("i", "is"): "am"
                }
                if (w_lower, nw) in sv_fixes:
                    fix = self.match_casing(next_tok["text"], sv_fixes[(w_lower, nw)])
                    grammar_issues.append({
                        "token_index": word_indices[pos_idx + 1],
                        "original": next_tok["text"],
                        "start": next_tok["start"],
                        "end": next_tok["end"],
                        "error_type": "grammar_sv_agreement",
                        "reason": f"Subject-verb agreement mismatch between '{tok['text']}' and '{next_tok['text']}'.",
                        "candidates": [{"word": fix, "score": 0.94}],
                        "confidence": 0.94
                    })

            # Rule 3: Modal verb + inflected third-person verb (e.g., "will deploys" -> "will deploy")
            if w_lower in {"will", "can", "could", "should", "would", "must", "may"} and pos_idx + 1 < len(word_indices):
                next_tok = tokens[word_indices[pos_idx + 1]]
                nw = next_tok["text"].lower()
                if nw.endswith("s") and not nw.endswith("ss") and len(nw) > 3 and nw[:-1] in self.vocab:
                    stem = self.match_casing(next_tok["text"], nw[:-1])
                    grammar_issues.append({
                        "token_index": word_indices[pos_idx + 1],
                        "original": next_tok["text"],
                        "start": next_tok["start"],
                        "end": next_tok["end"],
                        "error_type": "grammar_modal_verb",
                        "reason": f"Modal '{tok['text']}' should be followed by base verb '{stem}'.",
                        "candidates": [{"word": stem, "score": 0.88}],
                        "confidence": 0.88
                    })

        return grammar_issues

    # --- Main Pipeline ---
    def analyze(self, text, domain="general", check_grammar=False, confidence_threshold=0.55):
        tokens = self.tokenize_with_spans(text)
        word_indices = [i for i, t in enumerate(tokens) if t["is_word"]]
        issues = []

        for pos_idx, tok_idx in enumerate(word_indices):
            tok = tokens[tok_idx]
            word = tok["text"]
            lower = word.lower()

            if self.is_protected_token(word, tok_idx, tokens, domain=domain):
                continue

            prev_word = tokens[word_indices[pos_idx - 1]]["text"] if pos_idx > 0 else None
            next_word = tokens[word_indices[pos_idx + 1]]["text"] if pos_idx + 1 < len(word_indices) else None

            is_known = (lower in self.vocab) or (
                domain in self.domain_lexicons and (
                    lower in self.domain_lexicons[domain]["terms"] or
                    lower in self.domain_lexicons[domain]["abbreviations"]
                )
            )

            # Case A: Non-word spelling error
            if not is_known:
                raw_cands = self.generate_candidates(word, domain=domain)
                scored = [
                    {
                        "word": self.match_casing(word, c),
                        "score": self.score_candidate(word, c, prev_word, next_word, domain=domain)
                    }
                    for c in raw_cands
                ]
                scored.sort(key=lambda x: x["score"], reverse=True)
                top_cands = scored[:5]

                top_score = top_cands[0]["score"] if top_cands else 0.0
                recommended = top_cands[0]["word"] if (top_cands and top_score >= confidence_threshold) else word

                issues.append({
                    "token_index": tok_idx,
                    "original": word,
                    "start": tok["start"],
                    "end": tok["end"],
                    "error_type": "non_word",
                    "reason": "Word not found in vocabulary.",
                    "candidates": top_cands,
                    "recommended": recommended,
                    "confidence": top_score
                })

            # Case B: Real-word contextual error
            elif lower in self.word_to_confusion:
                group = self.word_to_confusion[lower]
                orig_score = self.score_candidate(word, lower, prev_word, next_word, domain=domain)
                alt_scored = []
                for alt in group:
                    if alt != lower:
                        s = self.score_candidate(word, alt, prev_word, next_word, domain=domain)
                        alt_scored.append({"word": self.match_casing(word, alt), "score": s})

                alt_scored.sort(key=lambda x: x["score"], reverse=True)
                if alt_scored:
                    best_alt = alt_scored[0]
                    margin = round(best_alt["score"] - orig_score, 4)
                    if best_alt["score"] >= confidence_threshold and margin >= 0.08:
                        all_cands = alt_scored + [{"word": word, "score": orig_score}]
                        issues.append({
                            "token_index": tok_idx,
                            "original": word,
                            "start": tok["start"],
                            "end": tok["end"],
                            "error_type": "real_word_context",
                            "reason": f"Context favors '{best_alt['word']}' over '{word}' (margin +{margin}).",
                            "candidates": all_cands,
                            "recommended": best_alt["word"],
                            "confidence": best_alt["score"]
                        })

        # Optional Grammar Check (Task B)
        if check_grammar:
            existing_indices = {iss["token_index"] for iss in issues}
            for g_iss in self.check_grammar(tokens, domain=domain):
                if g_iss["token_index"] not in existing_indices:
                    g_iss["recommended"] = (
                        g_iss["candidates"][0]["word"]
                        if g_iss["confidence"] >= confidence_threshold
                        else g_iss["original"]
                    )
                    issues.append(g_iss)

        issues.sort(key=lambda x: x["start"])

        # Build auto-corrected string
        corrected_tokens = [t["text"] for t in tokens]
        for iss in issues:
            if iss["recommended"] != iss["original"]:
                corrected_tokens[iss["token_index"]] = iss["recommended"]

        # Reconstruct text preserving exact whitespace
        result_parts = []
        last_idx = 0
        for i, tok in enumerate(tokens):
            result_parts.append(text[last_idx:tok["start"]])
            result_parts.append(corrected_tokens[i])
            last_idx = tok["end"]
        result_parts.append(text[last_idx:])
        corrected_text = "".join(result_parts)

        return {
            "original_text": text,
            "corrected_text": corrected_text,
            "domain": domain,
            "confidence_threshold": confidence_threshold,
            "issues": issues
        }