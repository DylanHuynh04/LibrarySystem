"""Academic citation generator (APA, IEEE, BibTeX) for 1-click export."""
import re

from backend.src.domain.entities import CitationBundle


def build_citations(
    title: str,
    author: str,
    publisher: str | None = None,
    publish_year: int | None = None,
    isbn: str | None = None,
) -> CitationBundle:
    year = str(publish_year) if publish_year else "n.d."
    pub = publisher or "University Press"
    isbn_part = f" ISBN: {isbn}." if isbn else ""
    key_author = re.sub(r"[^a-z0-9]", "", author.lower().split()[-1] if author.strip() else "author")
    key_year = str(publish_year) if publish_year else "nd"

    apa = f"{author} ({year}). {title}. {pub}.{isbn_part}".strip()
    ieee = f'{author}, "{title}," {pub}, {year}.{isbn_part}'.strip()
    bibtex = (
        f"@book{{{key_author}{key_year},\n"
        f"  author = {{{author}}},\n"
        f"  title = {{{title}}},\n"
        f"  publisher = {{{pub}}},\n"
        f"  year = {{{year}}}"
        + (f",\n  isbn = {{{isbn}}}" if isbn else "")
        + "\n}"
    )
    return CitationBundle(apa=apa, ieee=ieee, bibtex=bibtex)
