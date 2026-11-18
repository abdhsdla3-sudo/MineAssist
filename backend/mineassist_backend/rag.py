from __future__ import annotations

import json
import re
import unicodedata
import math
from dataclasses import dataclass
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
from .embeddings import EmbeddingProvider, EmbeddingUnavailableError, normalize_vector
from .recipe_intent import is_recipe_question

KNOWLEDGE_DIRECTORY = Path(__file__).resolve().parents[2] / "knowledge"


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


@dataclass(frozen=True)
class KnowledgeDocument:
    document_id: str
    title: str
    edition: str
    minecraft_version: str
    category: str
    mechanic: str
    source: str
    verified_on: str
    text: str
    keywords: tuple[str, ...]
    license: str | None = None
    attribution: str | None = None
    revision: int | None = None
    resource: str | None = None


@dataclass(frozen=True)
class RetrievalHit:
    document: KnowledgeDocument
    score: float
    method: str = "lexical"

    def to_dict(self) -> dict:
        return {
            "id": self.document.document_id,
            "title": self.document.title,
            "edition": self.document.edition,
            "minecraftVersion": self.document.minecraft_version,
            "category": self.document.category,
            "mechanic": self.document.mechanic,
            "source": self.document.source,
            "verifiedOn": self.document.verified_on,
            "text": self.document.text,
            "score": self.score,
            "retrievalMethod": self.method,
            **({"license": self.document.license, "attribution": self.document.attribution,
                "revision": self.document.revision} if self.document.license is not None else {}),
            **({"resource": self.document.resource} if self.document.resource is not None else {}),
        }


def load_documents(directory: Path = KNOWLEDGE_DIRECTORY) -> tuple[KnowledgeDocument, ...]:
    documents = []
    identifiers: set[str] = set()
    for path in sorted(directory.glob("*.json")):
        if path.stat().st_size > 1_048_576:
            raise ValueError(f"Knowledge file is too large: {path.name}")
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError(f"Knowledge root must be a list: {path.name}")
        for row in rows:
            fields = ("id", "title", "edition", "minecraft_version", "category", "mechanic", "source", "verified_on", "text")
            if not isinstance(row, dict) or any(not isinstance(row.get(field), str) or not row[field].strip() for field in fields):
                raise ValueError(f"Invalid knowledge metadata: {path.name}")
            limits = {"id": 100, "title": 200, "edition": 16, "minecraft_version": 32, "category": 32, "mechanic": 64, "source": 500, "verified_on": 10, "text": 1600}
            if any(len(row[field]) > limit or "§" in row[field] or any(not character.isprintable() and not (field == "text" and character == "\n") for character in row[field]) for field, limit in limits.items()):
                raise ValueError(f"Invalid knowledge text size or control characters: {path.name}")
            if row["edition"] not in {"java", "bedrock"} or row["category"] not in {"basic", "engineering"}:
                raise ValueError(f"Invalid knowledge edition or category: {path.name}")
            source = urlsplit(row["source"])
            if source.scheme != "https" or source.hostname is None or source.username is not None or source.password is not None:
                raise ValueError(f"Knowledge source must be an HTTPS reference: {path.name}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["verified_on"]):
                raise ValueError(f"Invalid knowledge verification date: {path.name}")
            date.fromisoformat(row["verified_on"])
            keywords = row.get("keywords")
            if not isinstance(keywords, list) or not 1 <= len(keywords) <= 64 or any(not isinstance(word, str) or not word.strip() or len(word) > 100 or "§" in word or not word.isprintable() for word in keywords):
                raise ValueError(f"Invalid knowledge keywords: {path.name}")
            if row["id"] in identifiers:
                raise ValueError(f"Duplicate knowledge id: {row['id']}")
            identifiers.add(row["id"])
            citation = (row.get("license"), row.get("attribution"), row.get("revision"))
            if any(value is not None for value in citation):
                if (citation[0] != "CC BY-NC-SA 3.0" or not isinstance(citation[1], str)
                        or not citation[1].strip() or len(citation[1]) > 200 or not citation[1].isprintable()
                        or type(citation[2]) is not int or citation[2] <= 0):
                    raise ValueError(f"Invalid knowledge attribution: {path.name}")
            resource = row.get("resource")
            if resource is not None and (not isinstance(resource, str) or not re.fullmatch(r"data/minecraft/recipe/[a-z0-9_/-]+\.json", resource)
                                         or ".." in resource or len(resource) > 200):
                raise ValueError(f"Invalid knowledge resource: {path.name}")
            documents.append(KnowledgeDocument(*(row[field] for field in fields), tuple(keywords), *citation, resource))
    if not documents:
        raise ValueError("Knowledge corpus is empty")
    return tuple(documents)


class KnowledgeRetriever:
    """Lexical baseline with optional in-memory cosine index; no vector DB dependency."""

    def __init__(self, documents: tuple[KnowledgeDocument, ...], embedding_provider: EmbeddingProvider | None = None) -> None:
        self.documents = documents
        self.semantic_documents = tuple(document for document in documents if not document.mechanic.startswith("recipe_"))
        self.embedding_provider = embedding_provider
        self.vectors: dict[str, tuple[float, ...]] = {}
        if embedding_provider is not None:
            try:
                vectors = []
                for offset in range(0, len(self.semantic_documents), 16):
                    batch = self.semantic_documents[offset:offset + 16]
                    embeddings = embedding_provider.embed(tuple(document.title + "\n" + document.text for document in batch), timeout_seconds=10)
                    if len(embeddings) != len(batch):
                        raise EmbeddingUnavailableError("Document embedding count mismatch")
                    vectors.extend(normalize_vector(vector) for vector in embeddings)
                if len({len(vector) for vector in vectors}) != 1:
                    raise EmbeddingUnavailableError("Document embedding dimensions mismatch")
                self.vectors = {document.document_id: vector for document, vector in zip(self.semantic_documents, vectors, strict=True)}
            except EmbeddingUnavailableError:
                # Failed indexing never prevents the ordinary lexical assistant from starting.
                self.vectors = {}

    def status(self) -> dict:
        return {"configured": self.embedding_provider is not None, "indexReady": bool(self.vectors), "method": "hybrid" if self.vectors else "lexical"}

    def retrieve(self, question: str, category: str, *, edition: str = "java", minecraft_version: str = "1.21.10", limit: int = 3, mechanic_prefix: str | None = None) -> tuple[RetrievalHit, ...]:
        if not 1 <= limit <= 10:
            raise ValueError("Retrieval limit must be between 1 and 10")
        query = _normalize(question)
        recipe_mode = mechanic_prefix is None and category == "basic" and is_recipe_question(query)
        candidates = tuple(document for document in self.documents if (document.edition, document.minecraft_version, document.category) == (edition, minecraft_version, category)
                           and (mechanic_prefix is None or document.mechanic.startswith(mechanic_prefix))
                           and (document.mechanic.startswith("recipe_") if recipe_mode else not document.mechanic.startswith("recipe_") or mechanic_prefix is not None and mechanic_prefix.startswith("recipe_")))
        query_vector = None
        if candidates and not recipe_mode and not (mechanic_prefix or "").startswith("recipe_") and self.vectors and self.embedding_provider is not None:
            try:
                embeddings = self.embedding_provider.embed((question,))
                if len(embeddings) != 1:
                    raise EmbeddingUnavailableError("Query embedding count mismatch")
                query_vector = normalize_vector(embeddings[0])
                if len(query_vector) != len(next(iter(self.vectors.values()))):
                    raise EmbeddingUnavailableError("Query embedding dimension mismatch")
            except EmbeddingUnavailableError:
                query_vector = None
        hits = []
        for document in candidates:
            score = 0
            for keyword in {_normalize(word) for word in document.keywords}:
                # Korean particles attach to nouns; English short words need boundaries.
                if re.search(r"[가-힣]", keyword):
                    matched = bool(re.search(r"(?<![가-힣])" + re.escape(keyword) + r"(?:으로|에서|을|를|이|가|은|는|의|도|에|로)?(?=$|\s|[?!.])", query)) if len(keyword) == 1 else keyword in query
                else:
                    matched = re.search(r"(?<![a-z0-9_])" + re.escape(keyword) + r"(?![a-z0-9_])", query) is not None
                score += int(matched)
            similarity = 0.0 if query_vector is None else math.fsum(left * right for left, right in zip(query_vector, self.vectors[document.document_id], strict=True))
            if score or query_vector is not None and similarity >= 0.6:
                hits.append(RetrievalHit(document, score + max(0.0, similarity), "lexical" if query_vector is None else "hybrid"))
        if recipe_mode and not hits:
            if any(word in query for word in ("작업대", "제작대", "판자", "원목")):
                return self.retrieve(question, category, edition=edition, minecraft_version=minecraft_version, limit=limit, mechanic_prefix="crafting")
            return ()
        return tuple(sorted(hits, key=lambda hit: (-hit.score, hit.document.document_id))[:limit])


def retrieval_query(question: str, finding_codes: tuple[str, ...] = ()) -> str:
    # Deterministic findings can select mechanics even when the question is vague.
    return " ".join((question, *finding_codes))
