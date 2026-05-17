from __future__ import annotations

import hashlib
import re
import tarfile
from collections.abc import Iterable
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from lovlykt.models import ParsedArticle, ParsedDocument, ParsedLink


REFERENCE_RE = re.compile(
    r"(?P<title>[A-Za-zÆØÅæøå0-9\- ]{3,80})?\s*§+\s*(?P<section>\d+[a-zA-Z]?(?:-\d+[a-zA-Z]?)?)"
)


def archive_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_archive_documents(path: Path) -> Iterable[tuple[str, str]]:
    with tarfile.open(path, "r:bz2") as archive:
        for member in archive.getmembers():
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            extracted = archive.extractfile(member)
            if extracted is None:
                continue
            yield member.name, extracted.read().decode("utf-8", errors="replace")


def parse_document(source_file: str, html: str) -> ParsedDocument:
    soup = BeautifulSoup(html, "html.parser")
    metadata = _parse_metadata(soup)
    title = _clean_text(soup.title.get_text(" ", strip=True)) if soup.title else metadata.get("title", "")
    dok_id = metadata.get("dokid", "")
    ref_id = metadata.get("refid", "")

    articles = [
        _parse_article(source_file, dok_id, article)
        for article in soup.select("main#dokument article.legalArticle")
    ]
    articles = [article for article in articles if article.plain_text or article.heading]

    html_tag = soup.find("html")
    language = ""
    if isinstance(html_tag, Tag):
        language = str(html_tag.get("lang") or "")
        if len(language) > 8:
            language = ""

    return ParsedDocument(
        source_file=source_file,
        dok_id=dok_id,
        ref_id=ref_id,
        title=title,
        short_title=metadata.get("titleShort", ""),
        language=language,
        ministry=metadata.get("ministry", ""),
        legal_area=metadata.get("legalArea", ""),
        date_in_force=metadata.get("dateInForce", ""),
        last_change_in_force=metadata.get("lastChangeInForce", ""),
        last_changed_by=metadata.get("lastChangedBy", ""),
        metadata=metadata,
        articles=articles,
    )


def detect_reference_query(query: str) -> tuple[str | None, str | None]:
    match = REFERENCE_RE.search(query)
    if not match:
        return None, None
    title = _clean_text(match.group("title") or "").lower() or None
    return title, f"§{match.group('section')}"


def _parse_metadata(soup: BeautifulSoup) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for dt in soup.select("header dl dt"):
        classes = dt.get("class") or []
        if not classes:
            continue
        dd = dt.find_next_sibling("dd")
        if not dd:
            continue
        metadata[str(classes[0])] = _clean_text(dd.get_text(" ", strip=True))
    return metadata


def _parse_article(source_file: str, dok_id: str, article: Tag) -> ParsedArticle:
    header = article.find(class_="legalArticleHeader")
    heading = _clean_text(header.get_text(" ", strip=True)) if header else ""
    paragraph_name = str(article.get("data-name") or "")
    lovdata_url = str(article.get("data-lovdata-url") or article.get("data-lovdata-URL") or "")

    legal_paragraphs = [
        node.get_text(" ", strip=True)
        for node in article.find_all("article", recursive=True)
        if _is_article_text_node(node)
    ]
    plain_text = _clean_text(" ".join(legal_paragraphs))

    amendments = [
        node.get_text(" ", strip=True)
        for node in article.find_all("article", class_="changesToParent", recursive=False)
    ]
    amendment_notes = _clean_text(" ".join(amendments))

    links = [
        ParsedLink(href=str(link.get("href") or ""), text=_clean_text(link.get_text(" ", strip=True)))
        for link in article.find_all("a", href=True)
    ]
    links = [link for link in links if link.href]

    return ParsedArticle(
        source_file=source_file,
        document_dok_id=dok_id,
        lovdata_url=lovdata_url,
        paragraph_name=paragraph_name,
        article_id=str(article.get("id") or ""),
        heading=heading,
        heading_path=_heading_path(article),
        plain_text=plain_text,
        amendment_notes=amendment_notes,
        html=str(article),
        links=links,
    )


def _heading_path(article: Tag) -> list[str]:
    path: list[str] = []
    parent = article.parent
    while isinstance(parent, Tag):
        if parent.name == "section" and "section" in (parent.get("class") or []):
            heading = parent.find(["h2", "h3", "h4", "h5", "h6"], recursive=False)
            if heading:
                path.append(_clean_text(heading.get_text(" ", strip=True)))
        parent = parent.parent
    return list(reversed(path))


def _is_article_text_node(node: Tag) -> bool:
    classes = set(str(class_name) for class_name in (node.get("class") or []))
    text_classes = {"legalP", "numberedLegalP", "legalNumberedP", "leddfortsettelse"}
    return bool(classes & text_classes)


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
