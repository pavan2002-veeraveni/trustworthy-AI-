"""Citation validator. Any id that was not retrieved for this request is a hard failure."""
import re
from collections.abc import Collection
from dataclasses import dataclass

from app.schemas.release_note import ReleaseNote

MARKER = re.compile(r"\[([^\[\]\s]+#\d+)\]")


@dataclass
class CitationResult:
    errors: list[dict]
    evidence_map: list[dict]

    @property
    def ok(self) -> bool:
        return not self.errors


def strip_markers(text: str) -> str:
    return MARKER.sub("", text).strip()


def validate_citations(note: ReleaseNote, allowed: Collection[str]) -> CitationResult:
    errors: list[dict] = []
    evidence_map: list[dict] = []

    def fail(field: str, kind: str, message: str) -> None:
        errors.append({"field": field, "type": kind, "message": message})

    if not note.citations:
        fail("citations", "missing_citations", "citations list is empty")
    for cid in note.citations:
        if cid not in allowed:
            fail("citations", "unknown_citation", f"'{cid}' is not one of the retrieved chunk ids")
    for i, change in enumerate(note.changes):
        ids = MARKER.findall(change)
        evidence_map.append({"change": strip_markers(change), "citations": ids})
        if not ids:
            fail(f"changes.{i}", "missing_citation", "change has no [chunk-id] marker")
        for cid in ids:
            if cid not in allowed:
                fail(f"changes.{i}", "unknown_citation", f"'{cid}' is not one of the retrieved chunk ids")
            elif cid not in note.citations:
                fail("citations", "unlisted_citation", f"'{cid}' is used in changes but not listed")
    return CitationResult(errors, evidence_map)
