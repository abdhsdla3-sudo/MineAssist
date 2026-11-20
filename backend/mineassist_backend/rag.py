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
from .survival import retrieval_hints as survival_hints, focus_mechanics
from .knowledge_intent import BULK_MECHANICS, allows_evidence, is_loot_question, is_enchantment_question, is_harvest_question, is_ore_location_question, explicit_loot_question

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
            if resource is not None and (not isinstance(resource, str) or not re.fullmatch(r"data/minecraft/(?:recipe|dimension_type|tags/block|loot_table|enchantment|worldgen/placed_feature)/[a-z0-9_/-]+\.json", resource)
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
        self.semantic_documents = tuple(document for document in documents if not document.mechanic.startswith("recipe_") and document.mechanic not in BULK_MECHANICS)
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

    def retrieve(self, question: str, category: str, *, edition: str = "java", minecraft_version: str = "1.21.10", limit: int = 3, mechanic_prefix: str | None = None, mechanics: tuple[str, ...] | None = None) -> tuple[RetrievalHit, ...]:
        if not 1 <= limit <= 10:
            raise ValueError("Retrieval limit must be between 1 and 10")
        query = _normalize(question)
        recipe_mode = mechanic_prefix is None and category == "basic" and is_recipe_question(query)
        if recipe_mode:
            # "철 갑옷" names a set; recipes exist only per piece.
            armor = re.search(r"(가죽|사슬|철|금|다이아몬드|다이아|네더라이트)\s*갑옷", query)
            if armor:
                material = "다이아몬드" if armor.group(1) == "다이아" else armor.group(1)
                query += " " + " ".join(f"{material} {piece}" for piece in ("투구", "흉갑", "레깅스", "부츠"))
                limit = max(limit, 4)
        candidates = tuple(document for document in self.documents if (document.edition, document.minecraft_version, document.category) == (edition, minecraft_version, category)
                           and (mechanic_prefix is None or document.mechanic.startswith(mechanic_prefix))
                           and (mechanics is None or document.mechanic in mechanics)
                           and allows_evidence(document.mechanic, question, document.keywords)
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
        specificity: dict[str, int] = {}
        # A Korean phrase in the question that names another document ("네더 요새") shadows the
        # shorter keyword inside it ("요새" = stronghold), so the shorter one does not match there.
        phrases = {keyword for document in candidates for keyword in map(_normalize, document.keywords)
                   if " " in keyword and re.search(r"[가-힣]", keyword) and keyword in query}
        for document in candidates:
            score = 0
            longest = 0
            own = {_normalize(word) for word in document.keywords}
            for keyword in own:
                # Korean particles attach to nouns; English short words need boundaries.
                if re.search(r"[가-힣]", keyword):
                    matched = bool(re.search(r"(?<![가-힣])" + re.escape(keyword) + r"(?:으로|에서|을|를|이|가|은|는|의|도|에|로)?(?=$|\s|[?!.]|어디|어떻게|얼마|뭐|많|캐|캘|이면)", query)) if len(keyword) == 1 else keyword in query
                else:
                    matched = re.search(r"(?<![a-z0-9_])" + re.escape(keyword) + r"(?![a-z0-9_])", query) is not None
                if matched and re.search(r"[가-힣]", keyword):
                    shadows = [phrase for phrase in phrases if phrase not in own and keyword in phrase and keyword != phrase]
                    if shadows and all(keyword not in query.replace(phrase, " ") for phrase in shadows):
                        matched = False
                score += int(matched)
                longest = max(longest, len(keyword) if matched else 0)
            specificity[document.document_id] = longest
            if score and document.mechanic in BULK_MECHANICS:
                if document.mechanic.startswith("loot_"):
                    # Prefer the named loot owner over an unrelated table whose
                    # possible output happens to match a word in the question.
                    owner = _normalize(document.title.split(" → ", 1)[0].split(" 전리품", 1)[0])
                    owner_match = max((len(word) for word in map(_normalize, document.keywords)
                                       if len(word) > 1 and word in owner and word in query), default=0)
                    score += min(4, owner_match / 2)
                if is_ore_location_question(question) and not explicit_loot_question(question):
                    score += 3 * int(document.mechanic == "ore_generation")
                elif is_enchantment_question(question):
                    score += 3 * int(document.mechanic == "enchantment_properties")
                elif is_loot_question(question):
                    score += 3 * int(document.mechanic.startswith("loot_"))
                elif is_harvest_question(question):
                    score += 3 * int(document.mechanic == "harvest_tool_requirement")
            indexed = query_vector is not None and document.document_id in self.vectors
            similarity = 0.0 if not indexed else math.fsum(left * right for left, right in zip(query_vector, self.vectors[document.document_id], strict=True))
            if score or query_vector is not None and similarity >= 0.6:
                hits.append(RetrievalHit(document, score + max(0.0, similarity), "hybrid" if indexed else "lexical"))
        if recipe_mode and not hits:
            if any(word in query for word in ("작업대", "제작대", "판자", "원목")):
                return self.retrieve(question, category, edition=edition, minecraft_version=minecraft_version, limit=limit, mechanic_prefix="crafting")
            return ()
        # On equal scores the longer matched keyword is the more specific subject
        # ("레드스톤 틱" over a generic "레드스톤").
        return tuple(sorted(hits, key=lambda hit: (-hit.score, hit.document.mechanic in BULK_MECHANICS,
                                                   -specificity[hit.document.document_id], hit.document.document_id))[:limit])


def retrieval_query(question: str, finding_codes: tuple[str, ...] = (), *, player_dimension: str | None = None) -> str:
    # Deterministic findings can select mechanics even when the question is vague.
    return " ".join((question, *finding_codes, survival_hints(question, player_dimension) if player_dimension is not None else "")).strip()


def retrieve_for_player(retriever: KnowledgeRetriever, question: str, dimension: str) -> tuple[RetrievalHit, ...]:
    query = retrieval_query(question, player_dimension=dimension)
    focus = focus_mechanics(question, dimension)
    dimension_mechanics = {"overworld_bed", "nether_bed", "end_bed", "overworld_water", "nether_water", "end_water"}
    if focus and set(focus) <= dimension_mechanics:
        # A bed mentioned in a compass question, or water in a farming question,
        # should not hide the actual subject behind a dimension-only filter.
        ordinary = retriever.retrieve(question, "basic")
        if any(hit.document.mechanic not in dimension_mechanics and
               any(len(word) >= 3 and _normalize(word) in _normalize(question) for word in hit.document.keywords)
               for hit in ordinary):
            focus, query = (), question
    if is_enchantment_question(question) or is_loot_question(question) and "ore_generation" not in focus:
        focus = ()
    hits = retriever.retrieve(query, "basic", mechanics=focus or None)
    if not hits and focus:
        hits = retriever.retrieve(query, "basic")
    if hits and all(hit.document.mechanic in BULK_MECHANICS for hit in hits):
        guides = retriever.retrieve(question, "basic", mechanics=tuple({doc.mechanic for doc in retriever.semantic_documents}))
        # Preserve a specific procedural guide alongside raw resource evidence;
        # otherwise a loot table can crowd out the conditions for using it.
        for guide in guides:
            if any(" " in word and len(word) >= 4 and _normalize(word) in _normalize(question) for word in guide.document.keywords):
                return (guide, *hits[:2])
    return hits
