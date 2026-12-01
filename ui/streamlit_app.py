"""Streamlit UI that talks to the FastAPI backend."""
import os

import requests
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Policy Assistant", page_icon="📄")
st.title("📄 Policy Assistant Agent")
st.caption("Ask about HR, Leave, Expense, WFH or IT Security policies. Answers come with page-level citations.")

with st.sidebar:
    st.header("Policies")
    uploads = st.file_uploader("Add policy PDFs (Dept_Doc-Name_v1.pdf)", type="pdf", accept_multiple_files=True)
    if st.button("Ingest / re-index"):
        files = [("files", (f.name, f.getvalue(), "application/pdf")) for f in uploads or []]
        result = requests.post(f"{API}/ingest", files=files, timeout=300).json()
        st.success(f"Indexed {result['chunks_indexed']} chunks from: {', '.join(result['departments'])}")
    try:
        health = requests.get(f"{API}/health", timeout=5).json()
        st.info(f"Mode: **{health['mode']}** · {health['chunks']} chunks indexed")
    except requests.RequestException:
        st.error(f"Backend not reachable at {API}")

question = st.text_input("Your question", placeholder="What is the daily meal allowance on business travel?")
if st.button("Ask", type="primary") and question.strip():
    with st.spinner("Searching policies..."):
        st.session_state.result = requests.post(f"{API}/query", json={"question": question}, timeout=120).json()

result = st.session_state.get("result")
if result:
    if not result["found"]:
        st.info(result["answer"])
    else:
        if result["conflict_detected"]:
            st.warning(f"⚠️ Version conflict: {result['conflict_details']}")
        st.markdown(f"### Answer\n{result['answer']}")
        st.markdown("### Citations")
        for c in result["citations"]:
            with st.container(border=True):
                st.markdown(f"**{c['doc_name']}** · {c['version']} · page {c['page']}")
                st.caption(f"“{c['quote']}”")
    st.caption(f"Answered in {result['mode']} mode")

    col1, col2 = st.columns(2)
    for col, helpful, label in [(col1, True, "👍 Helpful"), (col2, False, "👎 Not helpful")]:
        if col.button(label):
            requests.post(f"{API}/feedback", json={"query_id": result["query_id"], "helpful": helpful}, timeout=10)
            st.toast("Thanks for the feedback!")
