from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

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


@dataclass(frozen=True)
class RetrievalHit:
    document: KnowledgeDocument
    score: int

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
        }


def load_documents(directory: Path = KNOWLEDGE_DIRECTORY) -> tuple[KnowledgeDocument, ...]:
    documents = []
    identifiers: set[str] = set()
    for path in sorted(directory.glob("*.json")):
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError(f"Knowledge root must be a list: {path.name}")
        for row in rows:
            fields = ("id", "title", "edition", "minecraft_version", "category", "mechanic", "source", "verified_on", "text")
            if not isinstance(row, dict) or any(not isinstance(row.get(field), str) or not row[field].strip() for field in fields):
                raise ValueError(f"Invalid knowledge metadata: {path.name}")
            keywords = row.get("keywords")
            if not isinstance(keywords, list) or not keywords or any(not isinstance(word, str) or not word.strip() for word in keywords):
                raise ValueError(f"Invalid knowledge keywords: {path.name}")
            if row["id"] in identifiers:
                raise ValueError(f"Duplicate knowledge id: {row['id']}")
            identifiers.add(row["id"])
            documents.append(KnowledgeDocument(*(row[field] for field in fields), tuple(keywords)))
    if not documents:
        raise ValueError("Knowledge corpus is empty")
    return tuple(documents)


class KnowledgeRetriever:
    """Small deterministic lexical index; not an embedding/vector database."""

    def __init__(self, documents: tuple[KnowledgeDocument, ...]) -> None:
        self.documents = documents

    def retrieve(self, question: str, category: str, *, edition: str = "java", minecraft_version: str = "1.21.10", limit: int = 3) -> tuple[RetrievalHit, ...]:
        if not 1 <= limit <= 10:
            raise ValueError("Retrieval limit must be between 1 and 10")
        query = _normalize(question)
        hits = []
        for document in self.documents:
            if (document.edition, document.minecraft_version, document.category) != (edition, minecraft_version, category):
                continue
            score = 0
            for keyword in {_normalize(word) for word in document.keywords}:
                # Korean particles attach to nouns; English short words need boundaries.
                if re.search(r"[가-힣]", keyword):
                    matched = keyword in query
                else:
                    matched = re.search(r"(?<![a-z0-9_])" + re.escape(keyword) + r"(?![a-z0-9_])", query) is not None
                score += int(matched)
            if score:
                hits.append(RetrievalHit(document, score))
        return tuple(sorted(hits, key=lambda hit: (-hit.score, hit.document.document_id))[:limit])


def retrieval_query(question: str, finding_codes: tuple[str, ...] = ()) -> str:
    # Deterministic findings can select mechanics even when the question is vague.
    return " ".join((question, *finding_codes))
