"""Resolve institution name to IPEDS UnitID via fuzzy matching."""

import csv
import re
from functools import lru_cache
from pathlib import Path

from rapidfuzz import fuzz, process

from app.ingestion.schemas import ResolvedInstitution

# 2- and 4-year institutions from IPEDS HD2024; built by data/scripts/build_institutions.py
_INSTITUTIONS_CSV = Path(__file__).parents[1] / "data" / "institutions.csv"

# A name must score this high overall, and each of its words must be close to a word in the match.
# On 400 IPEDS names with typos and abbreviations: 93% resolved, none to the wrong college.
_MIN_NAME_SCORE = 90
_MIN_WORD_SCORE = 82
_MIN_LEAD = 2  # over the next-best college; same-named colleges stay unresolved without a state

_CONTROL_MAP = {"1": "public", "2": "private_nonprofit", "3": "private_forprofit"}
_LEVEL_MAP = {"1": "four_year", "2": "two_year"}
_ABBREVIATIONS = {
    "univ": "university",
    "coll": "college",
    "col": "college",
    "cmty": "community",
    "comm": "community",
    "inst": "institute",
    "saint": "st",
}
_IGNORED_WORDS = {"the", "at", "of", "in", "and"}


def _normalize(name: str) -> str:
    text = re.sub(r"['’.]", "", name.lower())
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    text = re.sub(r"\b(main campus|campus immersion)$", "", text)
    return " ".join(_ABBREVIATIONS.get(w, w) for w in text.split() if w not in _IGNORED_WORDS)


@lru_cache(maxsize=1)
def _load_names() -> list[tuple[str, dict]]:
    """(normalized name, institution) pairs, including each institution's aliases."""
    with open(_INSTITUTIONS_CSV, newline="", encoding="utf-8") as f:
        institutions = list(csv.DictReader(f))
    names = []
    for institution in institutions:
        # one-word aliases such as "ASU" are shared by too many institutions
        aliases = [a for a in institution["IALIAS"].split("|") if len(a.split()) > 1]
        for name in {_normalize(n) for n in (institution["INSTNM"], *aliases)} - {""}:
            names.append((name, institution))
    return names


def _words_match(a: str, b: str) -> bool:
    def covered(words: list[str], others: list[str]) -> bool:
        return all(max(fuzz.ratio(w, o) for o in others) >= _MIN_WORD_SCORE for w in words)

    return covered(a.split(), b.split()) and covered(b.split(), a.split())


def resolve(name: str, state: str | None = None) -> ResolvedInstitution:
    """Best confident match, or the name as given with no unit_id."""
    unresolved = ResolvedInstitution(name=name, state=state)
    query = _normalize(name)
    if not query:
        return unresolved

    names = [(n, i) for n, i in _load_names() if not state or i["STABBR"] == state.upper()]
    best: dict[str, tuple[float, dict]] = {}
    for matched, score, index in process.extract(
        query,
        [n for n, _ in names],
        scorer=fuzz.token_sort_ratio,
        score_cutoff=_MIN_NAME_SCORE,
        limit=20,
    ):
        institution = names[index][1]
        if _words_match(query, matched) and score > best.get(institution["UNITID"], (0,))[0]:
            best[institution["UNITID"]] = (score, institution)

    ranked = sorted(best.values(), key=lambda match: -match[0])
    if not ranked or (len(ranked) > 1 and ranked[0][0] - ranked[1][0] < _MIN_LEAD):
        return unresolved

    score, institution = ranked[0]
    return ResolvedInstitution(
        unit_id=institution["UNITID"],
        name=institution["INSTNM"],
        state=institution["STABBR"],
        institution_type=f"{_CONTROL_MAP[institution['CONTROL']]}_{_LEVEL_MAP[institution['ICLEVEL']]}",
        match_score=round(score / 100, 3),
    )
