"""Resolve institution name to IPEDS UnitID via fuzzy matching."""
from functools import lru_cache
from pathlib import Path

from app.ingestion.schemas import ResolvedInstitution

_IPEDS_CSV = Path(__file__).parents[4] / "data" / "fixtures" / "ipeds_sample.csv"

_CONTROL_MAP = {
    "1": "public",
    "2": "private_nonprofit",
    "3": "private_forprofit",
}
_LEVEL_MAP = {
    "1": "four_year",
    "2": "two_year",
    "3": "less_than_two_year",
}


@lru_cache(maxsize=1)
def _load_ipeds() -> list[dict]:
    import csv

    if not _IPEDS_CSV.exists():
        return []

    rows = []
    with open(_IPEDS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def resolve(name: str, state: str | None = None) -> ResolvedInstitution:
    """Fuzzy-match institution name. Returns best match or unresolved stub."""
    try:
        from rapidfuzz import fuzz, process
    except ImportError:
        return ResolvedInstitution(name=name, match_score=0.0)

    institutions = _load_ipeds()
    if not institutions:
        return ResolvedInstitution(name=name, match_score=0.0)

    candidates = institutions
    if state:
        state_filtered = [i for i in institutions if i.get("STABBR", "").upper() == state.upper()]
        if state_filtered:
            candidates = state_filtered

    names = [i["INSTNM"] for i in candidates]
    result = process.extractOne(name, names, scorer=fuzz.token_sort_ratio)

    if result is None:
        return ResolvedInstitution(name=name, match_score=0.0)

    matched_name, score, idx = result
    match_score = score / 100.0
    matched = candidates[idx]

    control = _CONTROL_MAP.get(matched.get("CONTROL", ""), None)
    level = _LEVEL_MAP.get(matched.get("ICLEVEL", ""), None)
    institution_type = f"{control}_{level}" if control and level else None

    return ResolvedInstitution(
        unit_id=matched.get("UNITID"),
        name=matched_name,
        state=matched.get("STABBR"),
        institution_type=institution_type,
        match_score=match_score,
        accredited=bool(matched.get("ACCREDAGCY")),
    )
