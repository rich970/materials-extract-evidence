"""Search PubMed and retrieve linked PMC full text when it is available."""

import os
import time
import xml.etree.ElementTree as ET
from typing import Any

import requests


EUTILS_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PUBMED_URL = "https://pubmed.ncbi.nlm.nih.gov"


def _get(endpoint: str, params: dict[str, str]) -> requests.Response:
    request_params = {
        **params,
        "tool": "materials_property_research",
    }
    api_key = os.getenv("NCBI_API_KEY")
    email = os.getenv("NCBI_EMAIL")
    if api_key:
        request_params["api_key"] = api_key
    if email:
        request_params["email"] = email

    time.sleep(0.11 if api_key else 0.34)
    response = requests.get(
        f"{EUTILS_URL}/{endpoint}.fcgi",
        params=request_params,
        timeout=30,
    )
    response.raise_for_status()
    return response


def search_pubmed(query: str, max_results: int = 10) -> list[dict[str, Any]]:
    """Search PubMed and return paper metadata, abstracts, and linked PMC text."""
    if not query.strip():
        raise ValueError("Enter a PubMed search query.")
    if max_results < 1:
        raise ValueError("max_results must be at least 1.")

    search_response = _get(
        "esearch",
        {
            "db": "pubmed",
            "term": query,
            "retmax": str(max_results),
            "retmode": "json",
        },
    )
    pmids = search_response.json()["esearchresult"]["idlist"]
    if not pmids:
        return []

    article_response = _get(
        "efetch",
        {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
        },
    )
    papers = _parse_pubmed_articles(article_response.text)
    _add_pmc_full_text(papers, pmids)
    return papers


def _add_pmc_full_text(papers: list[dict[str, Any]], pmids: list[str]) -> None:
    link_response = _get(
        "elink",
        {
            "dbfrom": "pubmed",
            "db": "pmc",
            "id": ",".join(pmids),
            "linkname": "pubmed_pmc",
            "retmode": "xml",
        },
    )
    root = ET.fromstring(link_response.text)
    pmcids: dict[str, str] = {}
    for link_set in root.findall(".//LinkSet"):
        pmid = link_set.findtext("./IdList/Id")
        link_db = link_set.find("./LinkSetDb")
        if not pmid or link_db is None:
            continue
        pmcid = link_db.findtext("./Link/Id")
        if pmcid:
            pmcids[pmid] = pmcid if pmcid.startswith("PMC") else f"PMC{pmcid}"

    if not pmcids:
        return

    full_text_response = _get(
        "efetch",
        {
            "db": "pmc",
            "id": ",".join(pmcids.values()),
            "retmode": "xml",
        },
    )
    full_text_by_pmcid = _parse_pmc_articles(full_text_response.text)
    for paper in papers:
        pmcid = pmcids.get(paper["pubmed_id"])
        if pmcid:
            paper["pmcid"] = pmcid
            paper["full_text"] = full_text_by_pmcid.get(pmcid)


def _parse_pmc_articles(xml_text: str) -> dict[str, str]:
    root = ET.fromstring(xml_text)
    full_text: dict[str, str] = {}
    for article in root.findall(".//article"):
        pmcid = next(
            (
                item.text
                for item in article.findall(".//article-id")
                if item.attrib.get("pub-id-type") in {"pmc", "pmcid"} and item.text
            ),
            None,
        )
        body = article.find(".//body")
        if not pmcid or body is None:
            continue
        pmcid = pmcid if pmcid.startswith("PMC") else f"PMC{pmcid}"
        paragraphs = [
            " ".join("".join(paragraph.itertext()).split())
            for paragraph in body.findall(".//p")
        ]
        full_text[pmcid] = "\n\n".join(text for text in paragraphs if text)
    return full_text


def _parse_pubmed_articles(xml_text: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_text)
    papers: list[dict[str, Any]] = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext(".//MedlineCitation/PMID")
        if not pmid:
            continue

        title_element = article.find(".//ArticleTitle")
        title = (
            "".join(title_element.itertext()).strip()
            if title_element is not None
            else "No title available"
        )
        authors = []
        for author in article.findall(".//AuthorList/Author"):
            name = " ".join(
                part
                for part in (
                    author.findtext("ForeName", default=""),
                    author.findtext("LastName", default=""),
                )
                if part
            )
            if name:
                authors.append(name)

        abstract_parts = []
        for abstract_node in article.findall(".//Abstract/AbstractText"):
            text = "".join(abstract_node.itertext()).strip()
            if text:
                label = abstract_node.attrib.get("Label")
                abstract_parts.append(f"{label}: {text}" if label else text)

        doi = next(
            (
                item.text
                for item in article.findall(".//ArticleIdList/ArticleId")
                if item.attrib.get("IdType") == "doi" and item.text
            ),
            None,
        )
        papers.append(
            {
                "pubmed_id": pmid,
                "title": title,
                "authors": authors,
                "abstract": "\n\n".join(abstract_parts),
                "doi": doi,
                "pubmed_url": f"{PUBMED_URL}/{pmid}/",
                "full_text": None,
            }
        )
    return papers
