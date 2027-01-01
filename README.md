# Materials Extract Evidence

A small proof of concept for searching PubMed, extracting material property
values and supporting text from papers, saving the evidence in SQLite, and
asking research questions about the saved records.

The workflow is intentionally simple:

1. Search PubMed with keywords.
2. Retrieve abstracts and linked PMC full text when available.
3. Filtered retrieved text, keeping only sentences containing a number and one of the units you specify.
4. Use LangExtract and Gemini to extract values with supporting text.
5. Save and query the extracted records in SQLite.

LLM extractions can be wrong. Check each extracted value and quotation against its source paper before relying on it. 
## Requirements

- Python 3.11 or later
- A Gemini API key for extraction and question answering
- **API cost warning:** Gemini API calls for property extraction and research
  answers may incur charges. Costs depend on the amount of paper text processed
  and can add up with larger searches. As a rough estimate, our runs have cost
  around £2 per 100 papers. Start with 5–10 papers and check your Google AI
  billing before increasing the retrieval limit.

- Internet access for PubMed retrieval and Gemini requests

## Installation

Run these commands from the repository root. A virtual environment is
recommended:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

Set the Gemini API key in your environment:

```bash
export GEMINI_API_KEY="your-api-key"
```

The Streamlit app also accepts the key in its password-masked sidebar field.
The notebook expects `GEMINI_API_KEY` to be set in the environment.

Optional PubMed API settings are `NCBI_API_KEY` and `NCBI_EMAIL`. The retriever
works without them, but identifying yourself with an email and using an NCBI
API key can help with higher request rates.

## Run the Streamlit app

From the repository root:

```bash
python -m streamlit run app.py
```

The app has three tabs:

- **Search and extract** — enter PubMed keywords, a property name, accepted
  units, and a paper limit; then retrieve papers, filter sentences, and extract
  evidence.
- **Stored evidence** — browse saved records, optionally filtering by property.
- **Ask a research question** — select a property and ask a question based on
  its stored records.

The SQLite database is created at `databases/material_properties.sqlite`.
Database files are local data and are excluded from Git.

## Run the notebook

Install the dependencies above, then launch Jupyter from the repository root:

```bash
jupyter notebook notebooks/material_property_pipeline.ipynb
```

The notebook shows each pipeline step directly, including the PubMed search,
unit-based sentence filtering, LangExtract call, SQLite save/read, and an
evidence-based research question.

## Project layout

```text
app.py                              Streamlit interface
notebooks/material_property_pipeline.ipynb
                                    Step-by-step pipeline example
src/retrievers/pubmed.py            PubMed search and PMC full-text retrieval
src/extractor.py                    Unit filter and LangExtract property extraction
src/sqlite.py                       SQLite evidence storage
src/insights.py                     Evidence-grounded question answering
requirements.txt                    Core Python dependencies
```
