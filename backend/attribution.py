from typing import Literal
from uuid import UUID
from pydantic import BaseModel, AwareDatetime

Classification = Literal["owned", "third-party", "unrelated", "unknown"]


class Decision(BaseModel):
    classification: Classification
    confidence: Literal["corroborated", "insufficient", "conflicting"]
    verification: Literal["unverified", "review"]
    reason: str
    gaps: list[str]
    supporting: list[UUID]
    sources: list[str]
    first_seen: AwareDatetime
    last_seen: AwareDatetime
    shadow: bool


def decide(records, tracked):
    claims = {"rdap": "registrant", "inventory": "custodian"}
    strong = [r for r in records if r.source in claims]
    parties = {r.observation[claims[r.source]] for r in strong}
    missing = sorted(set(claims) - {r.source for r in strong})
    classification = "unknown"
    if len(parties) > 1:
        confidence = "conflicting"
        reason = "Explicit custodianship and registration claims disagree."
        missing.append("Resolve conflicting claims: " + ", ".join(sorted(parties)))
    elif missing:
        confidence = "insufficient"
        reason = "Two independent declarations are required. Associations alone do not establish ownership."
    else:
        confidence = "corroborated"
        party = next(iter(parties))
        classification = {"violet": "owned", "partner": "third-party", "other": "unrelated"}[party]
        reason = f"Registration and the custodian declaration both identify {party}."
    times = [r.observed_at for r in records]
    return Decision(classification=classification, confidence=confidence,
                    verification="unverified" if confidence == "corroborated" else "review",
                    reason=reason, gaps=missing, supporting=sorted(r.id for r in strong),
                    sources=sorted({r.source for r in records}),
                    first_seen=min(times), last_seen=max(times),
                    shadow=classification == "owned" and not tracked)

def ownership(asset):
    if not asset.owner or not asset.synthetic or not asset.owner.synthetic:
        return "unknown"
    return {"Synthetic Violet Bank": "owned", "Synthetic Vendor": "third-party"}.get(
        asset.owner.name, "unknown")
