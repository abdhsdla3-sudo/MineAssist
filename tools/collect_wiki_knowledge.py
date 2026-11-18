"""Collect explicitly selected public wiki articles for a noncommercial RAG corpus.

No login, API, search endpoint, model training, or executable downloads are used.
The archive is research material, not automatically version-verified game knowledge.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

USER_AGENT = "MineAssistResearch/0.28.3 (AI-assisted noncommercial RAG research; github.com/abdhsdla3-sudo/MineAssist)"
HOSTS = {"en": "https://minecraft.wiki", "ko": "https://ko.minecraft.wiki"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
SKIP = {"script", "style", "noscript", "sup", "figure"}
SKIP_CLASSES = {"navbox", "infobox", "mw-editsection", "reference", "reflist", "toc", "gallery", "hatnote", "searchaux"}
TOPICS = [
    ("Nether", "네더"), ("The_End", "엔드"), ("Nether_portal", "네더_차원문"),
    ("End_portal", "엔드_차원문"), ("Bed", "침대"), ("Respawn_Anchor", "리스폰_정박기"),
    ("Water", "물"), ("Piglin", "피글린"), ("Enderman", "엔더맨"),
    ("Ender_Dragon", "엔더_드래곤"), ("Blaze", "블레이즈"), ("Eye_of_Ender", "엔더의_눈"),
    ("Hunger", "허기"), ("Food", "음식"), ("Shield", "방패"),
    ("Redstone_circuits", "레드스톤_회로"), ("Redstone_Dust", "레드스톤_가루"),
    ("Redstone_Torch", "레드스톤_횃불"), ("Redstone_Repeater", "레드스톤_중계기"),
    ("Redstone_Comparator", "레드스톤_비교기"), ("Redstone_Lamp", "레드스톤_조명"),
    ("Lever", "레버"), ("Tutorial:Redstone_logic", "튜토리얼/레드스톤_논리회로"),
]


class Node:
    def __init__(self, tag: str, attrs=()) -> None:
        self.tag, self.attrs, self.children = tag, dict(attrs), []


class ArticleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def excluded(node: Node) -> bool:
    return node.tag in SKIP or bool(set(node.attrs.get("class", "").split()) & SKIP_CLASSES)


def text_content(node: Node) -> str:
    if excluded(node):
        return ""
    if node.tag == "br":
        return " "
    return "".join(child if isinstance(child, str) else (" " if child.tag in {"td", "th", "li"} else "") + text_content(child) for child in node.children)


def nodes(node: Node):
    yield node
    for child in node.children:
        if isinstance(child, Node):
            yield from nodes(child)


def extract(html: str) -> dict:
    parser = ArticleParser()
    parser.feed(html)
    elements = list(nodes(parser.root))
    content = next((n for n in elements if n.attrs.get("id") == "mw-content-text"), parser.root)
    candidates = [n for n in nodes(content) if "mw-parser-output" in n.attrs.get("class", "").split()]
    main = max(candidates, key=lambda node: len(text_content(node)), default=None)
    if main is None:
        raise ValueError("Article body missing; do not ingest a challenge or error page")
    title = next((text_content(n).strip() for n in elements if n.attrs.get("id") == "firstHeading"), "")
    canonical = next((n.attrs.get("href") for n in elements if n.tag == "link" and n.attrs.get("rel") == "canonical"), None)
    license_url = next((n.attrs.get("href") for n in elements if n.tag == "link" and n.attrs.get("rel") == "license"), None)
    revision = re.search(r'"wgRevisionId"\s*:\s*(\d+)', html)
    if not title or not canonical or not revision or license_url != "https://creativecommons.org/licenses/by-nc-sa/3.0/":
        raise ValueError("Missing source/revision or unexpected license; manual review required")
    if urlsplit(canonical).hostname not in {"minecraft.wiki", "ko.minecraft.wiki"}:
        raise ValueError("Unexpected canonical source")
    sections, heading = [], "Introduction"

    def visit(node):
        nonlocal heading
        if excluded(node):
            return
        if node.tag in {"h2", "h3", "h4", "h5", "h6"}:
            heading = re.sub(r"\s+", " ", text_content(node)).strip()
        elif node.tag in {"p", "li", "tr"}:
            text = re.sub(r"\s+", " ", text_content(node)).strip()
            if len(text) >= (3 if node.tag == "tr" else 20):
                sections.append({"heading": heading, "text": text})
            return
        for child in node.children:
            if isinstance(child, Node):
                visit(child)

    visit(main)
    if sum(len(row["text"]) for row in sections) < 100:
        raise ValueError("Insufficient article text")
    last_modified = next((text_content(n).strip() for n in elements if n.attrs.get("id") == "footer-info-lastmod"), "")
    return {"title": title, "source": canonical, "revision": int(revision.group(1)),
            "license": "CC BY-NC-SA 3.0", "license_url": license_url,
            "attribution": "Minecraft Wiki contributors", "last_modified": last_modified,
            "sections": sections}


def allowed(robots: str, path: str) -> bool:
    """Match this client's most specific robots group, including wildcard paths."""
    groups, agents, directives = [], [], []
    for line in robots.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        if key.lower() == "user-agent":
            if directives:
                groups.append((agents, directives))
                agents, directives = [], []
            agents.append(value.lower())
        elif agents and key.lower() in {"allow", "disallow"} and value:
            directives.append((key.lower() == "allow", value))
    groups.append((agents, directives))
    matched = []
    for agents, directives in groups:
        specificity = max((0 if agent == "*" else len(agent) for agent in agents
                           if agent == "*" or agent in USER_AGENT.lower()), default=-1)
        if specificity >= 0:
            matched.append((specificity, directives))
    best = max((specificity for specificity, _ in matched), default=-1)
    rules = []
    for specificity, directives in matched:
        if specificity != best:
            continue
        for allow, value in directives:
            pattern = re.escape(value).replace(r"\*", ".*")
            pattern = pattern[:-2] + "$" if pattern.endswith(r"\$") else pattern
            if re.match(pattern, path):
                rules.append((len(value), allow))
    return max(rules, default=(0, True))[1]


def download(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,text/plain"})
    with urlopen(request, timeout=25) as response:
        data = response.read(4_000_001)
    if len(data) > 4_000_000:
        raise ValueError("Article exceeds collection size limit")
    return data


def collect(output: Path, delay: float = 1.5, topics=None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    manifest = {"collected_on": datetime.now(timezone.utc).date().isoformat(), "purpose": "Noncommercial MineAssist RAG research; no model weight training",
                "version_review": "Unreviewed latest wiki text; NOT asserted valid for Java 1.21.10",
                "pages": [], "failures": []}
    robots = {lang: download(host + "/robots.txt").decode("utf-8") for lang, host in HOSTS.items()}
    for en, ko in (TOPICS if topics is None else topics):
        for language, topic in (("en", en), ("ko", ko)):
            path = "/w/" + quote(topic, safe="/:_")
            url = HOSTS[language] + path
            stem = language + "-" + en.replace("/", "_").replace(":", "_")
            cached = False
            try:
                if not allowed(robots[language], path):
                    raise ValueError("Disallowed by robots policy")
                cache = output / (stem + ".html")
                cached = cache.exists()
                raw = cache.read_bytes() if cached else download(url)
                fetched_at = datetime.fromtimestamp(cache.stat().st_mtime, timezone.utc).isoformat() if cached else datetime.now(timezone.utc).isoformat()
                previous = output / (stem + ".json")
                if cached and previous.exists():
                    old = json.loads(previous.read_text(encoding="utf-8"))
                    if old.get("html_sha256") == hashlib.sha256(raw).hexdigest():
                        fetched_at = old.get("fetched_at", fetched_at)
                if not cached:
                    cache.write_bytes(raw)
                article = extract(raw.decode("utf-8"))
                article.update(language=language, fetched_at=fetched_at,
                               html_sha256=hashlib.sha256(raw).hexdigest(), requested_url=url)
                (output / (stem + ".json")).write_text(json.dumps(article, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                manifest["pages"].append({k: v for k, v in article.items() if k != "sections"} | {
                    "section_count": len(article["sections"]), "text_characters": sum(len(s["text"]) for s in article["sections"]),
                    "archive_file": stem + ".json"})
                print(language, topic, "OK", flush=True)
            except Exception as error:
                manifest["failures"].append({"source": url, "error": str(error)})
                print(language, topic, "FAILED", type(error).__name__, flush=True)
            (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if not cached:
                time.sleep(delay)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/wiki-import/pages"))
    parser.add_argument("--topics", type=Path, help="JSON list of explicit [English title, Korean title] pairs")
    args = parser.parse_args()
    topics = None if args.topics is None else json.loads(args.topics.read_text(encoding="utf-8"))
    if topics is not None and (not isinstance(topics, list) or not 1 <= len(topics) <= 500
            or any(not isinstance(pair, list) or len(pair) != 2 or any(not isinstance(title, str)
                       or not title or len(title) > 200 or "?" in title or "#" in title for title in pair) for pair in topics)):
        parser.error("topics must be 1..500 explicit article-title pairs")
    result = collect(args.output, topics=topics)
    print("Collected", len(result["pages"]), "articles; failures", len(result["failures"]))
