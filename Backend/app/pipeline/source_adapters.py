"""External source adapters producing ingest-compatible document payloads."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha1
from typing import Any
from urllib.parse import urlparse
from uuid import NAMESPACE_URL, uuid5

import httpx


@dataclass(frozen=True)
class SourceDocument:
    """Standard source document before chunking/embedding."""

    id: str
    title: str
    content: str
    metadata: dict[str, Any]


def _safe_title_from_url(url: str) -> str:
    parsed = urlparse(url)
    leaf = parsed.path.rstrip("/").split("/")[-1]
    if leaf:
        return leaf.replace("-", " ").replace("_", " ")
    return parsed.netloc or "web document"


def load_open_docs_from_urls(
    urls: list[str],
    *,
    timeout: float = 20.0,
    max_content_chars: int = 20000,
) -> list[dict[str, Any]]:
    """Load open documentation pages via jina reader proxy into document payloads."""

    docs: list[dict[str, Any]] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for url in urls:
            target = url.strip()
            if not target:
                continue
            reader_url = f"https://r.jina.ai/{target}"
            try:
                response = client.get(reader_url)
                response.raise_for_status()
            except Exception:
                continue

            content = response.text.strip()
            if not content:
                continue
            content = content[:max_content_chars]

            doc_id = str(uuid5(NAMESPACE_URL, target))
            docs.append(
                {
                    "id": doc_id,
                    "title": _safe_title_from_url(target),
                    "content": content,
                    "metadata": {
                        "source": target,
                        "source_type": "open-doc-url",
                        "source_doc_id": doc_id,
                        "provider": "jina-reader",
                    },
                }
            )
    return docs


def _decode_openalex_abstract(abstract_inverted_index: dict[str, list[int]] | None) -> str:
    if not abstract_inverted_index:
        return ""

    max_index = -1
    for positions in abstract_inverted_index.values():
        if positions:
            max_index = max(max_index, max(positions))
    if max_index < 0:
        return ""

    tokens = [""] * (max_index + 1)
    for token, positions in abstract_inverted_index.items():
        for position in positions:
            if 0 <= position < len(tokens):
                tokens[position] = token
    return " ".join(token for token in tokens if token).strip()


def load_openalex_works(
    *,
    query: str,
    max_results: int = 50,
    timeout: float = 20.0,
) -> list[dict[str, Any]]:
    """Load paper metadata/abstracts from OpenAlex and convert to document payloads."""

    if max_results <= 0:
        return []

    docs: list[dict[str, Any]] = []
    per_page = min(max_results, 50)
    cursor = "*"

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        while len(docs) < max_results:
            response = client.get(
                "https://api.openalex.org/works",
                params={
                    "search": query,
                    "per-page": per_page,
                    "cursor": cursor,
                },
            )
            response.raise_for_status()
            payload = response.json()

            results = payload.get("results", [])
            if not results:
                break

            for item in results:
                abstract_text = _decode_openalex_abstract(item.get("abstract_inverted_index"))
                if not abstract_text:
                    continue

                work_id = str(item.get("id") or "")
                title = str(item.get("title") or "Untitled")
                doi = str(item.get("doi") or "")
                publication_year = item.get("publication_year")
                primary_topic = (item.get("primary_topic") or {}).get("display_name")

                stable_key = work_id or doi or f"openalex::{title}::{sha1(abstract_text.encode('utf-8')).hexdigest()}"
                source_doc_id = str(uuid5(NAMESPACE_URL, stable_key))

                docs.append(
                    {
                        "id": source_doc_id,
                        "title": title,
                        "content": abstract_text,
                        "metadata": {
                            "source": work_id or "openalex",
                            "source_type": "openalex",
                            "source_doc_id": source_doc_id,
                            "provider": "openalex",
                            "doi": doi,
                            "publication_year": publication_year,
                            "topic": primary_topic,
                        },
                    }
                )
                if len(docs) >= max_results:
                    break

            next_cursor = ((payload.get("meta") or {}).get("next_cursor"))
            if not next_cursor:
                break
            cursor = str(next_cursor)

    return docs
