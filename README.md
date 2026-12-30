# GroundCheck AI

**Live demo:** [groundcheck-ai-hardik.streamlit.app](https://groundcheck-ai-hardik.streamlit.app/)  
**Source:** [github.com/hardikbhora/groundcheck-ai](https://github.com/hardikbhora/groundcheck-ai)

GroundCheck AI checks claims in an answer against user-provided reference text. It is a deterministic, rule-based heuristic checker: it does not use an external model and does not provide general-purpose semantic entailment.

## Validation results

| Case | Groundedness | Supported | Unsupported | Contradicted |
| --- | ---: | ---: | ---: | ---: |
| Supported example | 100% | 2 | 0 | 0 |
| Unsupported example | 0% | 0 | 2 | 0 |
| Mixed example | 50% | 1 | 0 | 1 |
| Refund-policy check | 33% | 1 | 1 | 1 |

The three built-in examples and the refund-policy check were manually verified in the deployed app. The automated suite has 21 tests and passed locally.

## Architecture and algorithm

- `groundcheck/claims.py` splits answer text into sentence-sized claims, including explicit `;`, `but`, and `whereas` boundaries.
- `groundcheck/evidence.py` normalizes words and ranks up to five reference sentences by weighted lexical overlap. Similarity is used for retrieval, not as proof.
- `groundcheck/checker.py` compares candidate evidence with each claim using lexical alignment plus deterministic checks for subject, action, object, quantities, negation, and policy qualifiers. It returns `SUPPORTED`, `UNSUPPORTED`, or `CONTRADICTED` with evidence and a reason.
- `groundcheck/cli.py` exposes the checker as a command-line tool. `app.py` provides the Streamlit interface and JSON download. `examples/cases.py` holds the original synthetic demo cases.

Groundedness is the fraction of claims marked `SUPPORTED`. With no extracted claims, the score is `0.0`; the UI displays `N/A` for that case.

## Requirements and setup

Python 3.14 or newer. The core and CLI use only the Python standard library. The web interface requires Streamlit 1.69.0. No API key or other service is needed.

From the project root in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run the web interface from the project root and keep the terminal open:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
```

Open <http://127.0.0.1:8501>. If that port is occupied, choose another available port with `--server.port`.

## CLI

Run a check with direct text:

```powershell
python -m groundcheck --reference "Employees may request five days of volunteer leave." --answer "Employees may request five days of volunteer leave."
```

Or read UTF-8 text files:

```powershell
python -m groundcheck --reference-file policy.txt --answer-file answer.txt
```

Run one or all built-in examples, optionally as JSON:

```powershell
python -m groundcheck --example supported
python -m groundcheck --example all --json
```

For regular checks, provide exactly one reference source (`--reference` or `--reference-file`) and one answer source (`--answer` or `--answer-file`). Example mode cannot be combined with text or file inputs.

## Tests

Run all 21 automated tests in the project-local environment:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Deployment

The app is deployed on [Streamlit Community Cloud](https://groundcheck-ai-hardik.streamlit.app/). To deploy a copy, connect the GitHub repository, select a branch, and set `app.py` as the entrypoint. Keep the pinned `requirements.txt` in the repository root. This app does not require secrets.

## Limitations

The checker uses fixed lexical and rule-based heuristics, not general-purpose semantic entailment. A matching vocabulary or high overlap does not establish that a claim is true. The rules can miss paraphrases, complex syntax, unit conversions, cross-sentence dependencies, and the scope of exceptions or conditions; they can also accept a misleading claim that evades the implemented checks. Review the returned evidence and reasons, especially for consequential decisions. The score is not model confidence or a calibrated probability.
