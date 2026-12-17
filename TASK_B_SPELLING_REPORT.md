# Domain-adaptive spelling: experimental contribution
BITS Pilani | NLP Applications Assignment 1 | Problem Statement 4 | Group 62

## Objective and design
Test whether terminology protection and domain-aware ranking improve spelling correction for healthcare and software engineering. Both strategies share the same tokenizer, derived English lexicon, proper-name/identifier safeguards, one-edit candidate generation and confidence logic. General disables domain resources. Adaptive protects valid domain terms, expands the candidate pool to include bounded two-edit domain candidates, and boosts domain candidates using local context within five neighboring tokens on each side. Words already known to the lexicon are retained. This makes real-word contextual errors a documented limitation, not a claimed contextual language-model capability.

The domain lexicon is grouped by concept: cardiology, metabolic and general clinical terminology; backend, infrastructure and programming. Manual domain selection is supported. Auto-domain identification counts exact keyword matches; evidence from both domains yields mixed, and absence of evidence yields general. It is a transparent heuristic and may misclassify sparse or ambiguous text.

Candidate ranking: one edit = 0.81, two edits = 0.65; +0.10 if a valid domain term, +0.03 per same-category context hit (max +0.06), +0.04 for common words, -0.09 for tokens at most three letters. Clamp maximum to 1. Confidence = top ranking score minus 0.12 when the top-two margin is <0.05, or minus 0.04 when margin is <0.10, otherwise unchanged. The decision threshold applies to this heuristic confidence, not calibrated probability. Conservative likely-name/identifier guards also apply. Candidate generation enumerates insertion, deletion, substitution, adjacent transposition. Optimal string alignment distance is used for scoring; two-edit search is bounded to domain terms with the same first letter. A score below threshold gives suggestions instead of auto-editing. No candidate retains the text.

Workflow: text -> tokenize with original offsets -> choose domain -> protect valid domain vocabulary/identifiers -> detect unknown words -> generate & rank -> confidence and ambiguity gate -> correct / suggest / retain -> user review. At integration, add grammar analysis with term protection and semantic assessment before the final user-approved output.

## Dataset and protocol
40 hand-authored sentences, 20 per domain; no patient information. Includes single and multiple typos, abbreviations, correct domain-specific sentences, telegraphic structures, ambiguity, potentially meaning-changing and real-word errors, and some grammar+spelling inputs. Labels here are **spelling-only**; grammar errors are intentionally left untouched. The dictionaries and scoring rules were established before constructing the held-out sentences; separately packaged development smoke cases are not counted. No training or threshold optimization on held-out results. All six settings are reported. A single synthetic dataset of this size is insufficient for claims of general clinical or software performance.

## Metrics
All lexical token calculations are case-insensitive and aligned by token position; here all source, gold and generated texts retain the same number of tokens.
- Correction accuracy = correctly restored erroneous tokens / total originally erroneous tokens.
- False correction rate = changed originally correct tokens / number of originally correct tokens.
- Terminology preservation = unchanged labelled originally correct domain term occurrences / labelled domain term occurrences.
- Exact sentence accuracy = sentences exactly matching gold spelling-only text / sentences.
- Meaning-anchor proxy = fraction of sentences in which every labelled expected meaning anchor has at least its expected occurrence count. This is NOT a full semantic preservation score. It misses changes in syntax, negation scope and meaning outside labelled anchors. The final integrated report needs independent human semantic assessment (preserved / changed / uncertain) using the original intended meaning and explicit criteria.

## Local experiment (Python 3.12)
40 sentences; 22 erroneous tokens; 195 originally correct tokens; 52 protected-term occurrences.
|Strategy|Threshold|Correction accuracy %|False correction %|Term preservation %|Meaning-anchor proxy %|Exact sentence %|
|---|---:|---:|---:|---:|---:|---:|
|General|0.55|81.82|1.03|98.08|87.50|85.00|
|General|0.70|77.27|0.51|100.00|87.50|85.00|
|General|0.85|13.64|0.00|100.00|57.50|55.00|
|Adaptive|0.55|90.91|0.51|100.00|95.00|92.50|
|Adaptive|0.70|90.91|0.51|100.00|95.00|92.50|
|Adaptive|0.85|81.82|0.00|100.00|92.50|90.00|

Default 0.70: general 17/22 corrections; adaptive 20/22. Both made one false change out of 195 correct tokens and preserved 52/52 labelled terms. The adaptive result is better by 13.64 percentage points overall; it is not better on every domain. Healthcare 10/11 in both; software 7/11 general versus 10/11 adaptive. Raising adaptive threshold to 0.85 avoids the one false correction but misses two additional genuine typos. Threshold choice should be based on separate validation and the cost of error, not simply the best held-out score.

## Observed failure analysis (adaptive, 0.70)
1. HE16: "The patient has sever chest pain." -> same. Intended "severe". The lexical known-word gate treats "sever" as valid. A contextual POS/LM ranker could resolve it; no automatic medical edit without user review.
2. SO04: "The API are returning a respnse." -> "The API are retuning a response." Correct spelling-only target: "The API are returning a response." "returning" is missing from the simplified derived lexicon; a plausible one-edit competitor is selected. This is vocabulary coverage/candidate ranking failure. A full morphology-aware dictionary or Task A model can reduce it. The grammar error "API are" is outside this module.
3. SO19: "The code should cache the date for the next query." -> same; intended "data". The system cannot disambiguate valid word choices using the weak local term-group heuristic. Contextual sentence representations and semantic review are future work.

## Critical design notes
Rule-based domain resources are inexpensive, deterministic, explainable and work offline in a virtual lab. A contextual embedding-based or fine-tuned model could handle real-word confusions, semantic relationships and more diverse phrasing, but requires pretrained resources, validation data, more compute and stronger safeguards. A hybrid of lexical protection and a contextual model is a plausible next step. The current engine is not a clinical decision tool.

Wrong terminology in a clinical note could alter a diagnosis, negation, dose or anatomical reference. Wrong configuration terminology in technical documentation could lead to incorrect implementation. High-confidence auto-edits should be disabled for meaning-sensitive tokens in the integrated application; offer alternatives and require explicit human review. Domain-specific vocabularies need validation and updates when new domains are added; a low-resource domain should start with conservative terminology protection and reviewed examples. Mixed-domain classification may benefit from segment-level tagging and named-entity recognition.

## Outstanding team work
Merge with Task A, integrate grammar categories, construct/review full spelling+grammar labels, rerun both strategies and confidence experiments on the integrated pipeline in the virtual lab, assess semantic preservation by independent review, compare at least two real writing-assistance products using common cases and document unavailable functionality, capture UI screenshots and assemble the final group report. These are not claimed as completed here.

## References
- BITS Pilani, NLP Applications Assignment 1, Problem Statement 4 (provided course instructions).
- SCOWL/Hunspell en_US English word list, Kevin Atkinson et al. Local packaged source and license notices: domain_spell/data/SCOWL-LICENSE.txt. The included general_words.txt is a derived lowercase alphabetic list with single affix expansions; not full Hunspell behavior.
- Optimal string alignment distance (restricted edit distance with adjacent transpositions), implemented locally.
- Python standard library (re, json, csv, unittest, pathlib, dataclasses, functools).
