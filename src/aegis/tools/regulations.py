"""Approved-document retrieval. Local overlap ranker, or Vertex AI RAG Engine when configured."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from aegis.textutil import tokens

_MIN_SCORE = 0.2


def score_chunk(query: str, title: str, text: str, keywords: list[str]) -> float:
    query_terms = set(tokens(query))
    if not query_terms:
        return 0.0
    body = set(tokens(text))
    title_terms = set(tokens(title))
    keyword_terms = {item.lower() for item in keywords}
    overlap = len(query_terms & body) / len(query_terms)
    return (
        overlap
        + (0.15 * len(query_terms & title_terms))
        + (0.45 * len(query_terms & keyword_terms))
    )


class LocalRegulationSearch:
    def __init__(self, documents: list[dict[str, Any]]) -> None:
        self._documents = documents

    def search(self, query: str, limit: int = 3) -> dict[str, Any]:
        ranked: list[dict[str, Any]] = []
        for doc in self._documents:
            keywords = [str(item) for item in doc.get("keywords", [])]
            title = str(doc["title"])
            for chunk in doc.get("chunks", []):
                text = str(chunk["text"])
                score = score_chunk(query, title, text, keywords)
                if score < _MIN_SCORE:
                    continue
                ranked.append(
                    {
                        "doc_id": doc["doc_id"],
                        "title": title,
                        "chunk_id": chunk["chunk_id"],
                        "excerpt": text[:400],
                        "score": round(score, 4),
                    }
                )
        ranked.sort(key=lambda item: (-float(item["score"]), str(item["doc_id"])))
        citations = ranked[: max(1, min(limit, 5))]
        return {
            "ok": True,
            "backend": "local",
            "synthetic": True,
            "row_count": len(citations),
            "citations": citations,
        }


def parse_rag_response(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize a retrieveContexts JSON body into citations."""
    container = payload.get("contexts") or payload.get("Contexts") or {}
    if isinstance(container, dict):
        raw_items = container.get("contexts") or container.get("Contexts") or []
    elif isinstance(container, list):
        raw_items = container
    else:
        raw_items = []
    citations = []
    for index, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or item.get("chunk") or "")
        source = str(
            item.get("sourceDisplayName")
            or item.get("source_display_name")
            or item.get("sourceUri")
            or item.get("source_uri")
            or f"rag-{index + 1}"
        )
        citations.append(
            {
                "doc_id": source,
                "title": source,
                "chunk_id": f"rag-{index + 1}",
                "excerpt": text[:400],
                "score": item.get("score"),
            }
        )
    return {
        "ok": True,
        "backend": "vertex-rag",
        "synthetic": False,
        "row_count": len(citations),
        "citations": citations,
    }


class VertexRagSearch:
    """Call Vertex AI RAG Engine retrieveContexts. Region must already be allowlisted."""

    def __init__(self, project: str, location: str, corpus: str) -> None:
        self._project = project
        self._location = location
        self._corpus = corpus

    def search(self, query: str, limit: int = 3) -> dict[str, Any]:
        if not self._corpus:
            return {
                "ok": False,
                "error_code": "rag_unconfigured",
                "message": "AEGIS_RAG_CORPUS is empty, so Vertex AI RAG Engine was not called.",
            }
        import google.auth
        from google.auth.transport.requests import Request as AuthRequest

        credentials, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        credentials.refresh(AuthRequest())
        url = (
            f"https://{self._location}-aiplatform.googleapis.com/v1beta1/"
            f"projects/{self._project}/locations/{self._location}:retrieveContexts"
        )
        body = {
            "vertex_rag_store": {"rag_resources": [{"rag_corpus": self._corpus}]},
            "query": {"text": query, "rag_retrieval_config": {"top_k": limit}},
        }
        request = Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {credentials.token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=30) as response:  # nosec B310
                payload = json.loads(response.read().decode("utf-8"))
        except URLError as exc:
            return {
                "ok": False,
                "error_code": "rag_unavailable",
                "message": f"Vertex AI RAG Engine could not be reached ({exc.reason}).",
            }
        if not isinstance(payload, dict):
            return {
                "ok": False,
                "error_code": "rag_unavailable",
                "message": "Unexpected RAG response.",
            }
        return parse_rag_response(payload)
