"""Deterministic comparison of a citation's author/year against the resolved paper."""

from __future__ import annotations

import unicodedata

from citation_auditor.arxiv import Paper
from citation_auditor.models import Citation

YEAR_TOLERANCE = 1  # preprint year vs publication year commonly differ by one


def surname(name: str) -> str:
    """'Ashish Vaswani', 'Vaswani, A.' and 'Vaswani' all give 'vaswani'. Accents and case are ignored."""
    name = name.split(",")[0] if "," in name else name
    last = name.split()[-1] if name.split() else ""
    folded = unicodedata.normalize("NFKD", last).encode("ascii", "ignore").decode()
    return folded.lower().strip(".")


def compare_metadata(citation: Citation, paper: Paper) -> list[str]:
    """Return human-readable mismatches; an empty list means the metadata agrees."""
    issues = []
    if abs(citation.year - paper.published.year) > YEAR_TOLERANCE:
        issues.append(f"year: cited {citation.year}, paper first appeared {paper.published.year}")

    actual = [surname(a) for a in paper.authors]
    cited = [surname(a) for a in citation.authors]
    if cited and actual and cited[0] != actual[0]:
        issues.append(f"first author: cited '{citation.authors[0]}', paper has '{paper.authors[0]}'")
    # The first author is reported above; here we only flag the other cited names.
    missing = [a for a, c in list(zip(citation.authors, cited))[1:] if c not in actual]
    if missing:
        issues.append(f"authors not on the paper: {', '.join(missing)}")
    return issues
