from dataclasses import dataclass, field


@dataclass(frozen=True)
class ParsedLink:
    href: str
    text: str


@dataclass(frozen=True)
class ParsedArticle:
    source_file: str
    document_dok_id: str
    lovdata_url: str
    paragraph_name: str
    article_id: str
    heading: str
    heading_path: list[str]
    plain_text: str
    amendment_notes: str
    html: str
    links: list[ParsedLink] = field(default_factory=list)

    @property
    def enriched_text(self) -> str:
        heading_path = " > ".join(self.heading_path)
        parts = [heading_path, self.heading, self.plain_text, self.amendment_notes]
        return "\n".join(part for part in parts if part)


@dataclass(frozen=True)
class ParsedDocument:
    source_file: str
    dok_id: str
    ref_id: str
    title: str
    short_title: str
    language: str
    ministry: str
    legal_area: str
    date_in_force: str
    last_change_in_force: str
    last_changed_by: str
    metadata: dict[str, str]
    articles: list[ParsedArticle]


@dataclass(frozen=True)
class SearchResult:
    article_id: int
    document_title: str
    short_title: str
    dok_id: str
    lovdata_url: str
    paragraph_name: str
    heading: str
    heading_path: list[str]
    snippet: str
    rank: float
    match_reason: str
