"""Marketing skill: deterministic virality and SEO heuristics."""

from __future__ import annotations

from typing import Any

PLATFORM_LIMITS: dict[str, dict[str, int]] = {
    "instagram": {"ideal_chars": 1200, "hashtags": 10},
    "facebook": {"ideal_chars": 800, "hashtags": 3},
    "youtube": {"ideal_chars": 3000, "hashtags": 5},
    "linkedin": {"ideal_chars": 1300, "hashtags": 5},
    "tiktok": {"ideal_chars": 300, "hashtags": 5},
    "x": {"ideal_chars": 260, "hashtags": 2},
}

HOOK_WORDS = ("how", "why", "top", "best", "secret", "stop", "never", "mistake", "proven", "ultimate")
CTA_WORDS = ("follow", "subscribe", "comment", "share", "link", "join", "save", "click", "download", "sign up")


def virality_score(text: str, platform: str = "generic") -> dict[str, Any]:
    """Deterministic 0-100 heuristic score; components explain the total."""
    body = text.strip()
    lowered = body.lower()
    if not body:
        return {"total": 0, "platform": platform, "components": {}}
    limits = PLATFORM_LIMITS.get(platform)

    first = lowered[:120]
    hook = 25 if ("?" in first or any(char.isdigit() for char in first) or any(word in first for word in HOOK_WORDS)) else 8

    length_fit = 25
    if limits:
        ratio = len(body) / limits["ideal_chars"]
        length_fit = 25 if 0.3 <= ratio <= 1.3 else max(5, int(25 - abs(ratio - 0.8) * 20))

    hashtags = sum(1 for word in body.split() if word.startswith("#"))
    ideal_tags = limits["hashtags"] if limits else 3
    if hashtags == 0:
        tag_fit = 8
    elif hashtags <= ideal_tags:
        tag_fit = 20
    else:
        tag_fit = max(4, 20 - (hashtags - ideal_tags) * 2)

    sentences = max(1, body.count(".") + body.count("!") + body.count("?"))
    avg_words = len(body.split()) / sentences
    readability = 15 if avg_words <= 15 else max(4, 15 - int(avg_words - 15))

    cta = 15 if any(word in lowered for word in CTA_WORDS) else 4

    total = min(100, hook + length_fit + tag_fit + readability + cta)
    return {
        "total": total,
        "platform": platform,
        "components": {
            "hook": hook,
            "length_fit": length_fit,
            "hashtags": {"count": hashtags, "ideal": ideal_tags, "score": tag_fit},
            "readability": readability,
            "cta": cta,
        },
    }


def seo_score(text: str, keywords: list[str]) -> dict[str, Any]:
    """Deterministic keyword-usage score with front-loading bonus."""
    body = text.strip()
    if not body or not keywords:
        return {"total": 0, "details": []}
    words = body.split()
    word_count = len(words) or 1
    lowered = body.lower()
    details: list[dict[str, Any]] = []
    for keyword in keywords:
        key = keyword.lower().strip()
        if not key:
            continue
        occurrences = lowered.count(key)
        density = occurrences * 100 / word_count
        front_loaded = key in lowered[:100]
        score = 20 if 0.5 <= density <= 3.0 else max(5, 20 - int(abs(density - 1.5) * 5))
        if front_loaded:
            score = min(25, score + 5)
        details.append(
            {
                "keyword": key,
                "occurrences": occurrences,
                "density_per_100_words": round(density, 2),
                "front_loaded": front_loaded,
                "score": score,
            }
        )
    total = min(100, sum(int(item["score"]) for item in details))
    return {"total": total, "details": details}
