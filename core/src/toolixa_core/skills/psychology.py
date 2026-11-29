"""Psychology skill: persuasion-trigger detection for content work."""

from __future__ import annotations

from typing import Any

TRIGGERS: dict[str, tuple[str, ...]] = {
    "curiosity": ("secret", "hidden", "nobody", "truth", "reveal", "what happens"),
    "urgency": ("now", "today", "hurry", "before", "last chance", "limited time"),
    "scarcity": ("only", "few", "limited", "exclusive", "running out"),
    "social_proof": ("everyone", "thousands", "million", "people love", "trending", "viral"),
    "authority": ("expert", "proven", "research", "study", "official", "certified"),
    "emotion": ("love", "fear", "amazing", "shocking", "heartbreaking", "inspiring", "painful"),
}


def hook_analysis(text: str) -> dict[str, Any]:
    """Detect which persuasion triggers a piece of content already uses."""
    padded = " " + " ".join(text.lower().split()) + " "
    detected: list[dict[str, str]] = []
    for trigger, cues in TRIGGERS.items():
        for cue in cues:
            if f" {cue} " in padded or f"{cue} " in padded[: len(cue) + 2]:
                detected.append({"trigger": trigger, "evidence": cue})
                break
    return {
        "detected": detected,
        "trigger_count": len(detected),
        "guidance": "use triggers honestly; manipulation damages long-term trust",
    }
