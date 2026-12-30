# GroundCheck AI

GroundCheck AI is a small, dependency-free groundedness checker for synthetic or user-provided policy text. It extracts answer claims, retrieves several potentially relevant reference sentences, then applies conservative lexical and rule-based checks. A lexical match by itself never proves support.

## Requirements and setup

Python 3.14 or newer. The core and CLI use only the standard library. The optional web UI uses Streamlit 1.69.0; no API key or external model is needed. From this directory, run the module directly:

```powershell
python -m groundcheck --example all
```

To create an isolated environment and install the UI dependency in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Launch the frontend from the project root with:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
```

Keep that terminal open while using the app, then open <http://127.0.0.1:8501>. If port 8501 is occupied, change `--server.port` to an available port. The core CLI can still run with the system Python and does not import Streamlit.

The public function is `groundcheck.check_groundedness(reference, answer)`. It returns claim records with the original claim, verdict, evidence excerpt, and reason, plus `groundedness_score` (supported claims divided by all claims). For zero claims the score is `0.0`; the CLI explicitly labels that there were no claims.

## Run the CLI

Direct text:

```powershell
python -m groundcheck --reference "Employees may request five days of volunteer leave." --answer "Employees may request five days of volunteer leave."
```

Text files:

```powershell
python -m groundcheck --reference-file policy.txt --answer-file answer.txt
```

Examples and JSON:

```powershell
python -m groundcheck --example supported
python -m groundcheck --example all --json
```

Use exactly one reference source and one answer source for a regular check. Example mode runs the bundled, original synthetic policy cases. JSON output is intended for simple scripting and does not expose lexical scores as confidence.

## Algorithm

1. Split the answer into sentence-sized claims. Explicit semicolons and contrastive `but`/`whereas` clauses are split; other clauses stay intact to preserve conditions.
2. Normalize words for retrieval while retaining negations, modal verbs, quantities, units, and restrictive terms. A small alias map handles a few straightforward paraphrases such as “employees/staff” and “request/ask.”
3. Rank up to five reference sentences by token overlap. Consider candidates in rank order rather than trusting the top match.
4. Support requires strong token alignment and no detected quantity or qualifier conflict. A lower quantity explicitly allowed by an evidence maximum can be supported. A matching fact with an incompatible quantity/unit or negation is `CONTRADICTED`; dropped conditions or weak evidence are `UNSUPPORTED`. If candidate sentences both support and contradict the same claim, return `UNSUPPORTED` and report the conflict.
5. The groundedness score is the fraction of `SUPPORTED` claims. `CONTRADICTED` claims do not count as supported.

## Example output

```text
Example: supported
[SUPPORTED] Staff can ask for as many as five days of paid volunteer leave per calendar year.
  Evidence: Employees may request up to five days of paid volunteer leave each calendar year.
  Reason: The evidence aligns with the claim and preserves its checked quantities and qualifiers.
Groundedness score: 1.00
```

Exact wording can vary as the rules are refined; the verdicts and evidence are computed from the text rather than being keyed to the example names.

## Tests

```powershell
python -m unittest discover -s tests -v
```

If testing the frontend in the project environment:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

## Deployment

For Streamlit Community Cloud, push the project to GitHub and create an app using the repository, branch, and `app.py` as the entrypoint. Keep `requirements.txt` in the repository root so the service installs the pinned Streamlit version. The app needs no secrets. See the [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [dependency guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies).

## Limitations and next improvement

This is a transparent heuristic baseline, not a semantic entailment model. The small alias list only recognizes selected paraphrases; novel paraphrases, implied facts, complex unit conversions, cross-sentence dependencies, exceptions with broad scope, and syntactically complex conditions may be missed. Sentence splitting is intentionally conservative and may leave multiple factual clauses together. A misleading claim can still pass if it shares enough vocabulary and escapes the explicit checks; review evidence excerpts for consequential decisions.

The Streamlit interface presents the checker's returned evidence and reasons; it does not add a semantic model or make the score a probability. An empty answer has no claims, so the interface shows `N/A` instead of a percentage.

A useful next improvement would be a compact, tested policy-fact parser that represents subjects, actions, quantities, modalities, and conditions as structured slots, while keeping the same no-model/no-service constraint.
