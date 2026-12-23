"""Hallucination evaluator: label each claim against its cited chunks."""
import json

from app.services import prompts
from app.services.llm import LLMProvider
from app.services.text import negated, numbers, sentences, tokens


def rule_judge(claim: str, evidence: str) -> tuple[str, str]:
    """Deterministic lexical judge used offline. Coarse: it cannot understand paraphrase."""
    words = set(tokens(claim))
    if not words or not evidence:
        return "UNSUPPORTED", "no cited evidence"
    overlap, best = max(((len(words & set(tokens(s))) / len(words), s) for s in sentences(evidence)),
                        default=(0.0, ""))
    missing_numbers = numbers(claim) - numbers(best)
    if overlap >= 0.8 and not missing_numbers and negated(claim) == negated(best):
        return "SUPPORTED", "restates an evidence sentence"
    if overlap >= 0.6 and (missing_numbers or negated(claim) != negated(best)):
        return "CONTRADICTED", f"conflicts with: {best}"
    coverage = len(words & set(tokens(evidence))) / len(words)
    if coverage >= 0.85 and not numbers(claim) - numbers(evidence):
        return "SUPPORTED", "covered by the cited chunks"
    return "UNSUPPORTED", "not found in the cited chunks"


class EvaluatorAgent:
    def __init__(self, provider: LLMProvider):
        self.provider = provider
        self.source = "rule_judge" if provider.name == "mock" else "llm_judge"

    def judge(self, claim: str, evidence: str) -> tuple[str, str]:
        if self.source == "rule_judge" or not evidence:
            return rule_judge(claim, evidence)
        raw = self.provider.complete([
            {"role": "system", "content": prompts.JUDGE},
            {"role": "user", "content": f"CLAIM: {claim}\nEVIDENCE:\n{evidence}"}], 0.0)
        try:
            data = json.loads(raw)
            label = str(data["label"]).upper()
            if label in {"SUPPORTED", "UNSUPPORTED", "CONTRADICTED"}:
                return label, str(data.get("reason", ""))
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
        return "UNSUPPORTED", "judge returned an unreadable verdict (counted conservatively)"

    def evaluate(self, claims: list[dict], chunks: dict[str, str]) -> list[dict]:
        results = []
        for claim in claims:
            evidence = "\n".join(chunks[c] for c in dict.fromkeys(claim["cited_ids"]) if c in chunks)
            label, reason = self.judge(claim["text"], evidence)
            results.append({**claim, "evidence": evidence, "label": label, "reason": reason})
        return results
