"""Claim extraction and hallucination metrics."""
from collections import Counter
from collections.abc import Iterable

from app.schemas.release_note import ReleaseNote

from .citation_service import MARKER, strip_markers
from .text import sentences

SEVERITY = {"SUPPORTED": 0, "UNSUPPORTED": 1, "CONTRADICTED": 2}


def extract_claims(note: ReleaseNote) -> list[dict]:
    """One claim per summary sentence (cites the whole note) and per change (cites its markers)."""
    claims = [{"field": "summary", "text": strip_markers(s), "cited_ids": list(note.citations)}
              for s in sentences(note.summary) if len(strip_markers(s)) > 3]
    claims += [{"field": f"changes.{i}", "text": strip_markers(c), "cited_ids": MARKER.findall(c)}
               for i, c in enumerate(note.changes)]
    return claims


def hallucination_metrics(labels: Iterable[str]) -> dict:
    counts = Counter(labels)
    total = sum(counts.values())
    unsupported, contradicted = counts["UNSUPPORTED"], counts["CONTRADICTED"]
    return {
        "total_claims": total,
        "supported": counts["SUPPORTED"],
        "unsupported": unsupported,
        "contradicted": contradicted,
        "hallucination_rate": round((unsupported + contradicted) / total * 100, 2) if total else 0.0,
        "severity_score": round((unsupported + 2 * contradicted) / total, 4) if total else 0.0,
    }
