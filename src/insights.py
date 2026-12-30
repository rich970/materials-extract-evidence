"""Answer research questions using extracted evidence records."""

import json
import os

from google import genai


def answer_question(
    question: str,
    records: list[dict[str, object]],
    model: str = "gemini-3.5-flash-lite",
) -> str:
    """Ask an LLM to synthesize database records and cite the source PMIDs."""
    if not question.strip():
        raise ValueError("Enter a research question.")
    if not records:
        return "No evidence records are available for this question."

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Set the GEMINI_API_KEY environment variable.")

    prompt = (
        "Answer the research question using only the evidence records below. "
        "Cite every factual claim with its PMID in square brackets. Distinguish "
        "observed evidence from proposed research directions, and mention when "
        "the records are insufficient to support a conclusion.\n\n"
        f"Research question: {question}\n"
        f"Evidence records:\n{json.dumps(records, ensure_ascii=False)}"
    )
    with genai.Client(api_key=api_key) as client:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
        )
    if not response.text:
        raise RuntimeError("The research question model returned an empty response.")
    return response.text
