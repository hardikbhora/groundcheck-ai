"""Streamlit interface for the existing GroundCheck checker."""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from examples.cases import CASES
from groundcheck import GroundednessResult, check_groundedness


st.set_page_config(page_title="GroundCheck AI", page_icon="✓", layout="wide")


def _reset_inputs() -> None:
    """Clear the editable inputs and the most recent analysis."""
    st.session_state["reference_text"] = ""
    st.session_state["answer_text"] = ""
    st.session_state.pop("analysis", None)
    st.session_state["upload_nonce"] = st.session_state.get("upload_nonce", 0) + 1


def _load_uploaded_text(uploaded: Any) -> str:
    """Decode an uploaded UTF-8 text file."""
    return uploaded.getvalue().decode("utf-8-sig")


def _result_payload(reference: str, answer: str, result: GroundednessResult) -> dict[str, object]:
    """Include the analyzed snapshot with the checker's actual result."""
    return {"reference": reference, "answer": answer, **result.to_dict()}


st.session_state.setdefault("upload_nonce", 0)

st.title("GroundCheck AI")
st.caption("Verify AI-generated answers against source documents.")

st.subheader("Try a demonstration")
demo_col, load_col = st.columns([3, 1])
with demo_col:
    selected_demo = st.selectbox(
        "Example case",
        options=["Choose a case", *CASES.keys()],
        format_func=lambda name: name.replace("_", " ").title() if name != "Choose a case" else name,
        key="selected_demo",
    )
with load_col:
    st.write("")
    load_demo = st.button("Load example", key="load_example", use_container_width=True)
if load_demo:
    if selected_demo == "Choose a case":
        st.warning("Choose one of the three cases first.")
    else:
        example = CASES[selected_demo]
        st.session_state["reference_text"] = example["reference"]
        st.session_state["answer_text"] = example["answer"]
        st.session_state.pop("analysis", None)

st.subheader("Your inputs")
upload_ref_col, upload_answer_col = st.columns(2)
with upload_ref_col:
    reference_upload = st.file_uploader(
        "Reference .txt file (optional)", type=["txt"], key=f"reference_upload_{st.session_state['upload_nonce']}"
    )
with upload_answer_col:
    answer_upload = st.file_uploader(
        "Answer .txt file (optional)", type=["txt"], key=f"answer_upload_{st.session_state['upload_nonce']}"
    )

use_uploads_col, _ = st.columns([1, 3])
with use_uploads_col:
    use_uploads = st.button("Use selected files", key="use_uploads", use_container_width=True)
if use_uploads:
    try:
        if reference_upload is not None:
            st.session_state["reference_text"] = _load_uploaded_text(reference_upload)
        if answer_upload is not None:
            st.session_state["answer_text"] = _load_uploaded_text(answer_upload)
        st.session_state.pop("analysis", None)
        if reference_upload is None and answer_upload is None:
            st.session_state["input_notice"] = "Select at least one .txt file first."
        else:
            st.session_state.pop("input_notice", None)
    except UnicodeDecodeError:
        st.session_state["input_notice"] = "The selected file is not valid UTF-8 text."
if notice := st.session_state.pop("input_notice", None):
    st.warning(notice)

reference = st.text_area(
    "Reference document",
    placeholder="Paste the policy or source text here…",
    height=250,
    key="reference_text",
)
answer = st.text_area(
    "AI-generated answer",
    placeholder="Paste the answer you want to check here…",
    height=250,
    key="answer_text",
)

analyze_col, reset_col, _ = st.columns([1.5, 1, 3])
with analyze_col:
    analyze = st.button("Analyze Groundedness", type="primary", key="analyze", use_container_width=True)
with reset_col:
    st.button("Clear inputs", key="reset", on_click=_reset_inputs, use_container_width=True)

if analyze:
    if not reference.strip():
        st.session_state.pop("analysis", None)
        st.session_state["analysis_error"] = "Add a reference document before analyzing."
    else:
        result = check_groundedness(reference, answer)
        st.session_state["analysis"] = {
            "reference": reference,
            "answer": answer,
            "result": result,
        }
        st.session_state.pop("analysis_error", None)

if error := st.session_state.pop("analysis_error", None):
    st.warning(error)

analysis = st.session_state.get("analysis")
if analysis and (analysis["reference"] != reference or analysis["answer"] != answer):
    st.session_state.pop("analysis", None)
    analysis = None
    st.info("Inputs changed. Run analysis again to update these results.")

if analysis:
    result = analysis["result"]
    assert isinstance(result, GroundednessResult)
    claims = result.claims
    counts = {
        "SUPPORTED": sum(item.verdict == "SUPPORTED" for item in claims),
        "UNSUPPORTED": sum(item.verdict == "UNSUPPORTED" for item in claims),
        "CONTRADICTED": sum(item.verdict == "CONTRADICTED" for item in claims),
    }

    st.divider()
    st.header("Analysis results")
    metric_cols = st.columns(5)
    metric_cols[0].metric("Groundedness", f"{result.groundedness_score:.0%}" if claims else "N/A")
    metric_cols[1].metric("Total claims", len(claims))
    metric_cols[2].metric("Supported", counts["SUPPORTED"])
    metric_cols[3].metric("Unsupported", counts["UNSUPPORTED"])
    metric_cols[4].metric("Contradicted", counts["CONTRADICTED"])

    if claims:
        st.markdown("#### Verdict distribution")
        st.bar_chart(
            {"Verdict": list(counts), "Claims": list(counts.values())},
            x="Verdict",
            y="Claims",
            horizontal=True,
            height=180,
        )
    else:
        st.info("No claims were found in the answer. Groundedness is not available for zero claims.")

    st.markdown("#### Claim details")
    if not claims:
        st.caption("There are no claim cards to display.")
    for index, item in enumerate(claims, start=1):
        with st.container(border=True):
            st.markdown(f"**Claim {index} · {item.verdict}**")
            st.text(item.claim)
            st.markdown("**Evidence**")
            st.text(item.evidence if item.evidence else "No relevant evidence excerpt was found.")
            st.markdown("**Reason**")
            st.write(item.reason)

    payload = _result_payload(analysis["reference"], analysis["answer"], result)
    st.download_button(
        "Download analysis as JSON",
        data=json.dumps(payload, indent=2, ensure_ascii=False),
        file_name="groundcheck-analysis.json",
        mime="application/json",
        key="download_analysis",
    )

with st.expander("How it works and limitations"):
    st.write(
        "GroundCheck splits an answer into claims, retrieves several reference sentences using lexical overlap, "
        "then applies conservative checks for factual alignment, quantities, negation, and policy qualifiers. "
        "Similarity ranks evidence; it does not prove entailment."
    )
    st.write(
        "The groundedness score is the proportion of claims marked SUPPORTED, not model confidence or a calibrated probability. "
        "This lightweight rule-based checker can miss unfamiliar paraphrases, complex conditions, and relationships across sentences. "
        "Review the evidence and reasons for consequential decisions."
    )
