from urllib.parse import urlparse


TRUSTED_DOMAINS = {
    "gov": 5,
    "edu": 5,
    "who.int": 5,
    "worldbank.org": 5,
    "oecd.org": 5,
    "imf.org": 5,
    "nature.com": 5,
    "science.org": 5,
    "arxiv.org": 4,
    "reuters.com": 4,
    "apnews.com": 4,
    "bbc.com": 4,
    "nytimes.com": 4,
    "theguardian.com": 4,
    "wikipedia.org": 3,
    "medium.com": 2,
    "substack.com": 2,
    "reddit.com": 2,
    "x.com": 1,
    "twitter.com": 1,
    "facebook.com": 1,
    "tiktok.com": 1,
}


def _domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


def _score_domain(domain: str) -> tuple[int, str]:
    for trusted, score in TRUSTED_DOMAINS.items():
        if domain == trusted or domain.endswith("." + trusted):
            if score >= 5:
                return score, "high"
            if score >= 4:
                return score, "medium_high"
            if score >= 3:
                return score, "medium"
            if score >= 2:
                return score, "low_medium"
            return score, "low"

    if domain.endswith(".gov") or ".gov." in domain:
        return 5, "high"
    if domain.endswith(".edu") or ".edu." in domain:
        return 5, "high"
    if domain.endswith(".org"):
        return 3, "medium"

    return 2, "unknown"


def source_credibility(url: str, claim: str | None = None) -> dict:
    """
    Estimate source credibility from URL/domain.
    This tool does not verify factual correctness. It only gives a routing-level credibility signal.
    """
    if not url or not isinstance(url, str):
        return {
            "ok": False,
            "error": "url is required",
            "score": 0,
            "rating": "invalid",
            "notes": ["Missing or invalid URL."],
        }

    domain = _domain_from_url(url)
    score, rating = _score_domain(domain)

    notes = []

    if rating == "high":
        notes.append("Source domain is commonly associated with official, academic, or institutional information.")
    elif rating == "medium_high":
        notes.append("Source domain is commonly associated with professional news or indexed research.")
    elif rating == "medium":
        notes.append("Source may be useful, but important claims should be cross-checked.")
    elif rating == "low_medium":
        notes.append("Source may contain useful opinion or commentary, but should not be treated as primary evidence.")
    elif rating == "low":
        notes.append("Social platforms are weak evidence unless used as primary posts from the original actor.")
    else:
        notes.append("Domain is not in the known credibility list. Cross-check with stronger sources.")

    if claim:
        notes.append("This tool does not verify the claim itself; use lookup/fetch/papers for evidence.")

    return {
        "ok": True,
        "url": url,
        "domain": domain,
        "claim": claim,
        "score": score,
        "rating": rating,
        "notes": notes,
    }