"""Extract evidence-backed property values from paper text with LangExtract."""

import os
import re
from typing import Any

import langextract as lx


_EXAMPLE = lx.data.ExampleData(
    text="The Curie temperature of iron was measured to be 1043 K.",
    extractions=[
        lx.data.Extraction(
            extraction_class="property_value",
            extraction_text="The Curie temperature of iron was measured to be 1043 K.",
            attributes={"material": "iron", "value": "1043", "units": "K"},
        )
    ],
)


_NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    r"(?:[eE][-+]?\d+)?"
)


def filter_sentences_by_value_and_unit(
    text: str, units: list[str]
) -> list[str]:
    """Return sentences containing a numeric value and one of the given units."""
    if not units or any(not unit.strip() for unit in units):
        raise ValueError("Provide at least one non-empty unit.")

    unit_patterns = [
        re.compile(
            rf"(?<![A-Za-z]){re.escape(unit.strip())}(?![A-Za-z0-9])",
            re.IGNORECASE,
        )
        for unit in units
    ]
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())

    return [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
        and _NUMBER_PATTERN.search(sentence)
        and any(pattern.search(sentence) for pattern in unit_patterns)
    ]


def extract_property(
    paper: dict[str, Any],
    property_name: str,
    model: str = "gemini-3.5-flash-lite",
) -> list[dict[str, str]]:
    """Extract property values with verbatim supporting sentences from a paper."""
    if not property_name.strip():
        raise ValueError("Enter a property to extract.")
    if "filtered_full_text" in paper:
        filtered_text = paper["filtered_full_text"]
        if isinstance(filtered_text, list):
            text = "\n".join(filtered_text)
        else:
            text = str(filtered_text)
        if not text.strip():
            return []
    else:
        text = paper.get("full_text") or paper.get("abstract") or ""
    if not text.strip():
        return []
    if not paper.get("pubmed_id"):
        raise ValueError("The paper must include its PubMed ID.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Set the GEMINI_API_KEY environment variable.")

    prompt = (
        f"Extract every value explicitly reported for {property_name}. Do not "
        "infer or calculate values. For each value, extract the complete "
        "verbatim sentence that supports it and attach these attributes: "
        "material, value, and units. Keep numbers and units as written; use an "
        "empty string when units are not stated. Do not return a record unless "
        "the source text directly supports it."
    )
    result = lx.extract(
        text_or_documents=text,
        prompt_description=prompt,
        examples=[_EXAMPLE],
        model_id=model,
        api_key=api_key,
    )

    records = []
    for extraction in result.extractions:
        attributes = extraction.attributes or {}
        material = attributes.get("material", "")
        value = attributes.get("value", "")
        units = attributes.get("units", "")
        context = extraction.extraction_text.strip()
        if isinstance(material, list):
            material = " ".join(material)
        if isinstance(value, list):
            value = " ".join(value)
        if isinstance(units, list):
            units = " ".join(units)
        if not str(material).strip() or not str(value).strip() or not context:
            continue
        records.append(
            {
                "material": str(material).strip(),
                "property_name": property_name,
                "value": str(value).strip(),
                "units": str(units).strip(),
                "context": context,
                "pubmed_id": str(paper["pubmed_id"]),
                "title": str(paper.get("title") or "No title available"),
                "pubmed_url": str(paper.get("pubmed_url") or ""),
            }
        )
    return records
