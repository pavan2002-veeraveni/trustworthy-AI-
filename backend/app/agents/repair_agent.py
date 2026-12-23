"""Repair agent: turn exact errors into a targeted instruction and keep the good fields."""
import json

MAX_ATTEMPTS = 3
FIELDS = {"title", "audience", "summary", "changes", "breaking", "citations"}


def format_errors(errors: list[dict]) -> str:
    return "; ".join(f"{e['field']}: {e['message']}" for e in errors)


def broken_fields(errors: list[dict]) -> set[str]:
    """Fields the model may rewrite. Changes and citations are coupled, so they move together."""
    broken = {e["field"].split(".")[0] for e in errors}
    if "$" in broken or not broken <= FIELDS:
        return set(FIELDS)
    if broken & {"changes", "citations"}:
        broken |= {"changes", "citations"}
    return broken


class RepairAgent:
    def instruction(self, errors: list[dict], source: str = "Validation") -> str:
        fields = ", ".join(sorted(broken_fields(errors)))
        return (f"{source} failed -> {format_errors(errors)}. Fix ONLY these fields: {fields}; "
                "keep the other fields unchanged. Return the complete JSON object.")

    def messages(self, base: list[dict], raw: str, instruction: str) -> list[dict]:
        return base + [{"role": "assistant", "content": raw}, {"role": "user", "content": instruction}]

    def merge(self, previous: dict | None, raw: str, errors: list[dict]) -> str:
        """Enforce 'preserve valid fields' in code rather than trusting the model to do it."""
        if previous is None:
            return raw
        try:
            regenerated = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        if not isinstance(regenerated, dict):
            return raw
        broken = broken_fields(errors)
        merged = {k: v for k, v in previous.items() if k in FIELDS and k not in broken}
        merged |= {k: v for k, v in regenerated.items() if k in broken}
        return json.dumps(merged)
