# BITS Pilani — NLP Applications Assignment 1
## Group 62 | Problem Statement 4 | Task B spelling contribution

This standalone Python module implements **domain-adaptive spell checking** for healthcare/clinical communication and software engineering/technical documentation. It is intended to be merged into the team's existing Task A Flask application, alongside the separately assigned grammar-correction module. It is not a complete Task B submission or a replacement for Task A.

### Open the browser demo on Windows (Python 3.10+)
1. Extract the entire ZIP.
2. Open the extracted folder and double-click `run.bat`.
3. The browser opens the local app automatically. Select Healthcare or Software, enter text, and click **Check spelling**.
4. The Evaluation, Dataset, and Report tabs show the recorded experiment and provide downloads.
5. Keep the black console window open while using the app; close it or press Ctrl+C to stop.
If no browser opens, copy the local URL printed in the console. If Python is unavailable, the batch file displays its installation instructions.

The new optional demo uses the Python standard-library HTTP server and needs no pip install. It does not replace the teammates' Flask application. Run it from any OS with `python local_app.py`.

### Run (Python 3.10+)
From this directory:
```sh
python -m domain_spell "The patient has tachycarda." --domain healthcare --strategy adaptive --threshold 0.70
python -m domain_spell "The serializtion module processes JSON." --domain software --strategy general
python -m unittest discover -s tests -v
python evaluate.py
```
No pip packages, internet, model downloads, or API keys are required for the core. The packaged English word list derives from the locally installed SCOWL/Hunspell en_US dictionary; the original notices are bundled. Evaluation writes CSV and JSON files to results/. The optional Flask example requires Flask.

### Team merge guide
1. Extract the ZIP and copy the entire `domain_spell/` directory (including data) into the existing Flask project root. Do not overwrite Task A files.
2. Call the public function in a Task B route:
```python
from domain_spell import correct_text

result = correct_text(
    text="The patient has tachycarda.",
    domain="healthcare",      # healthcare | software | auto | mixed | general
    strategy="adaptive",      # general | adaptive
    threshold=0.70,
)
print(result["corrected"])
print(result["decisions"])
```
3. Alternatively, copy `integration_example.py` and register its Flask blueprint:
```python
from integration_example import domain_spell_bp
app.register_blueprint(domain_spell_bp)
```
The optional POST /api/domain-spell accepts JSON: {"text":"The patient has tachycarda.","domain":"healthcare","strategy":"adaptive","threshold":0.70}. Use a new endpoint or adapt the existing UI without duplicating Task A routes. The example has been syntax-checked but not executed with Flask in the unavailable teammate app.
4. Expose a domain selector and threshold in the existing UI. Render candidates and their ranking scores from `decisions`; each record includes the original token and zero-based offsets (end exclusive). `changes` contains auto-applied edits; action=suggest requires review; action=protected or retain should remain unchanged. The UI should allow users to undo or reject even auto-applied edits.
5. Add grammar correction after spelling in a single pipeline. Pass the protected domain vocabulary to the grammar layer so it does not modify specialized terms. Grammar offsets must be relative to the post-spelling text, not the original string. Recalculate final combined metrics against jointly labelled spelling + grammar expectations; never treat the supplied spelling-only labels as combined gold.
6. For consistent comparisons, agree with the Task A owner on common general/base spelling resources. If needed, construct `DomainSpellChecker(general_words=your_word_iterable)` and call `analyze(...)`. This changes baseline results: rerun the same dataset and clearly document the merged comparator. Candidate generation here is standalone and does not call the unprovided Task A model.
7. Run in BITS virtual lab, capture UI screenshots, and retain the exact execution logs. Virtual lab and Flask merge remain the responsibility of the team because their files and environment have not been provided.

### Files
- domain_spell/ — reusable engine, offline word resources and CLI.
- datasets/heldout.json — 40 manually authored labelled test sentences (20 per domain), spelling-only expected output, category, protected terms and meaning anchors.
- datasets/development_examples.json — separate smoke examples; not in the held-out evaluation.
- datasets/create_dataset.py — reproducible authored labels.
- evaluate.py — two strategies, three thresholds, metrics by domain, detailed predictions and failures.
- tests/ — unit tests.
- results/ — locally executed experiment CSV/JSON and log.
- integration_example.py — optional Flask blueprint.
- TASK_B_SPELLING_REPORT.md — methodology, formulas, actual results, limitations and integration requirements.
- CONTRIBUTION.md — proposed contribution scope, to be updated by team after review and integration.

### Scope / academic integrity
This package is a working spelling-only starting point. The team must inspect and understand the code, verify the dataset annotations, disclose tool assistance according to its academic policy, and validate the combined assignment. It does not contain grammar correction, Task A evaluation, final integrated screenshots, formal semantic evaluation, or external product tests.
