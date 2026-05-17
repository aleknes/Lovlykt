from pathlib import Path

from lovlykt.parser import detect_reference_query, iter_archive_documents, parse_document

ARCHIVE = Path("data/raw/gjeldende-lover.tar.bz2")


def _load(source_name: str):
    for source_file, html in iter_archive_documents(ARCHIVE):
        if source_file.endswith(source_name):
            return parse_document(source_file, html)
    raise AssertionError(f"Missing fixture in archive: {source_name}")


def test_parses_straffeloven_metadata_and_articles():
    doc = _load("nl-20050520-028.xml")

    assert doc.title == "Lov om straff (straffeloven)"
    assert doc.dok_id == "NL/lov/2005-05-20-28"
    assert doc.ref_id == "lov/2005-05-20-28"
    assert doc.legal_area == "Strafferett"
    assert len(doc.articles) > 300
    assert doc.articles[0].lovdata_url == "NL/lov/2005-05-20-28/§1"


def test_finds_arbeidsmiljoloven_section_15_7():
    doc = _load("nl-20050617-062.xml")
    section = next(article for article in doc.articles if article.lovdata_url.endswith("/§15-7"))

    assert "arbeidsmiljø" in doc.title.lower()
    assert "Vern mot usaklig oppsigelse" in section.heading
    assert "saklig begrunnet" in section.plain_text


def test_tolerates_malformed_html_lang_attribute():
    doc = _load("nl-20200507-040.xml")

    assert "bredbåndsutbyggingsloven" in doc.title
    assert doc.dok_id == "NL/lov/2020-05-07-40"
    assert doc.language == ""
    assert doc.articles


def test_extracts_links_from_article():
    doc = _load("nl-20050520-028.xml")
    article = next(article for article in doc.articles if article.lovdata_url.endswith("/§5"))

    assert any(link.href.startswith("lov/") for link in article.links)


def test_detect_reference_query():
    title, paragraph = detect_reference_query("arbeidsmiljøloven § 15-7")

    assert title == "arbeidsmiljøloven"
    assert paragraph == "§15-7"
