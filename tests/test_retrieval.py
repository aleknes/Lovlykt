from lovlykt.models import SearchResult
from lovlykt.retrieval import _fuse_results


def _row(article_id: int, reason: str, heading: str = "§ 15-7. Vern mot usaklig oppsigelse"):
    return {
        "id": article_id,
        "document_title": "Lov om arbeidsmiljø, arbeidstid og stillingsvern mv.",
        "short_title": "Arbeidsmiljøloven",
        "dok_id": "NL/lov/2005-06-17-62",
        "lovdata_url": "NL/lov/2005-06-17-62/§15-7",
        "paragraph_name": "§15-7",
        "heading": heading,
        "heading_path": ["Kapittel 15. Opphør av arbeidsforhold"],
        "plain_text": "Arbeidstaker kan ikke sies opp uten at det er saklig begrunnet.",
        "amendment_notes": "",
        "_score": 1.0,
        "_reason": reason,
    }


def test_fuse_results_prefers_exact_match():
    results = _fuse_results(
        exact_results=[_row(1, "exact")],
        keyword_results=[_row(2, "keyword", "§ 1-1. Lovens formål"), _row(1, "keyword")],
        vector_results=[_row(2, "vector")],
        limit=2,
    )

    assert isinstance(results[0], SearchResult)
    assert results[0].article_id == 1
    assert "exact" in results[0].match_reason
