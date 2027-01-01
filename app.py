"""Streamlit interface for the simple paper-to-property-evidence workflow."""

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from extractor import extract_property, filter_sentences_by_value_and_unit
from insights import answer_question
from retrievers.pubmed import search_pubmed
from sqlite import EvidenceDatabase


DATABASE_PATH = PROJECT_ROOT / "databases" / "material_properties.sqlite"


def _database() -> EvidenceDatabase:
    return EvidenceDatabase(DATABASE_PATH)


def _set_api_key(api_key: str) -> None:
    if api_key.strip():
        os.environ["GEMINI_API_KEY"] = api_key.strip()


def _available_properties(database: EvidenceDatabase) -> list[str]:
    records = database.get_records(limit=5000)
    return sorted(
        {
            str(record["property_name"])
            for record in records
            if record.get("property_name")
        },
        key=str.casefold,
    )


st.set_page_config(page_title="Materials Evidence", layout="wide")
st.title("Materials Property Evidence")
st.caption(
    "Search PubMed, extract property values with supporting text, and query "
    "the saved evidence."
)

with st.sidebar:
    st.header("Gemini API")
    api_key = st.text_input(
        "API key",
        type="password",
        help="Used for extraction and research questions. It is not written to disk.",
    )
    st.caption("Alternatively, set GEMINI_API_KEY in the environment.")

search_tab, evidence_tab, question_tab = st.tabs(
    ["Search and extract", "Stored evidence", "Ask a research question"]
)

with search_tab:
    st.subheader("Search papers and extract evidence")
    with st.form("search_form"):
        search_query = st.text_input(
            "PubMed keywords",
            value="curie temperature magnetic materials",
        )
        property_name = st.text_input("Property to extract", value="Curie temperature")
        unit_text = st.text_input(
            "Accepted units (comma-separated)",
            value="K, °C",
            help="Only sentences containing a number and one of these units are sent to LangExtract.",
        )
        max_papers = st.number_input(
            "Maximum papers",
            min_value=1,
            max_value=100,
            value=5,
        )
        run_search = st.form_submit_button(
            "Search and extract",
            type="primary",
        )

    if run_search:
        units = [unit.strip() for unit in unit_text.split(",") if unit.strip()]
        if not search_query.strip():
            st.error("Enter PubMed search keywords.")
        elif not property_name.strip():
            st.error("Enter a property to extract.")
        elif not units:
            st.error("Enter at least one unit.")
        elif not (api_key.strip() or os.getenv("GEMINI_API_KEY")):
            st.error("Enter a Gemini API key or set GEMINI_API_KEY in the environment.")
        else:
            _set_api_key(api_key)
            with st.spinner("Searching PubMed and extracting property values..."):
                papers = search_pubmed(
                    search_query.strip(),
                    max_results=int(max_papers),
                )
                evidence: list[dict[str, str]] = []
                for paper in papers:
                    source_text = paper.get("full_text") or paper.get("abstract") or ""
                    paper["filtered_full_text"] = filter_sentences_by_value_and_unit(
                        source_text,
                        units,
                    )
                    evidence.extend(extract_property(paper, property_name.strip()))

                _database().save_records(evidence)
                st.session_state["last_search"] = {
                    "query": search_query.strip(),
                    "property_name": property_name.strip(),
                    "papers": papers,
                    "evidence": evidence,
                }

    last_search = st.session_state.get("last_search")
    if last_search:
        st.markdown(f"### Results for “{last_search['query']}”")
        st.write(
            f"Retrieved {len(last_search['papers'])} papers and extracted "
            f"{len(last_search['evidence'])} evidence records."
        )
        paper_summary = [
            {
                "PMID": paper["pubmed_id"],
                "Title": paper["title"],
                "PMC full text": bool(paper.get("full_text")),
                "Filtered sentences": len(paper.get("filtered_full_text", [])),
            }
            for paper in last_search["papers"]
        ]
        if paper_summary:
            st.dataframe(
                pd.DataFrame(paper_summary),
                hide_index=True,
                width="stretch",
            )
        else:
            st.info("PubMed did not return any papers for this search.")
        if last_search["evidence"]:
            st.dataframe(
                pd.DataFrame(last_search["evidence"]),
                hide_index=True,
                width="stretch",
            )
        else:
            st.info("No property values were extracted from the filtered sentences.")

with evidence_tab:
    st.subheader("Browse saved evidence")
    evidence_database = _database()
    properties = _available_properties(evidence_database)
    property_filter = st.selectbox(
        "Property",
        options=[None, *properties],
        format_func=lambda value: value or "All properties",
        key="evidence_property_filter",
    )
    evidence_limit = st.number_input(
        "Maximum records",
        min_value=1,
        max_value=5000,
        value=200,
        key="evidence_limit",
    )
    records = evidence_database.get_records(
        property_filter,
        limit=int(evidence_limit),
    )
    if records:
        st.dataframe(
            pd.DataFrame(records),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No matching evidence is saved yet. Run a search and extraction first.")
    st.caption(f"Database: {DATABASE_PATH}")

with question_tab:
    st.subheader("Ask about stored evidence")
    question_database = _database()
    properties = _available_properties(question_database)
    question_property = st.selectbox(
        "Property to use",
        options=[None, *properties],
        format_func=lambda value: value or "All properties",
        key="question_property",
    )
    question_limit = st.number_input(
        "Maximum evidence records for the answer",
        min_value=1,
        max_value=5000,
        value=200,
        key="question_limit",
    )
    research_question = st.text_area(
        "Research question",
        value=(
            "Based on the evidence, what patterns or promising research "
            "directions might help identify materials with higher Curie temperatures?"
        ),
    )
    if st.button("Answer question", type="primary"):
        records = question_database.get_records(
            question_property,
            limit=int(question_limit),
        )
        if not research_question.strip():
            st.error("Enter a research question.")
        elif not records:
            st.info("There are no matching evidence records to answer from.")
        elif not (api_key.strip() or os.getenv("GEMINI_API_KEY")):
            st.error("Enter a Gemini API key or set GEMINI_API_KEY in the environment.")
        else:
            _set_api_key(api_key)
            with st.spinner("Generating an answer from the saved evidence..."):
                answer = answer_question(research_question.strip(), records)
            st.markdown(answer)
