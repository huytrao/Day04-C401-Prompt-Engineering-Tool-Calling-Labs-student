from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import urlparse

import requests

from tools._shared import TIMEOUT, domain, err


OFFICIAL_DOMAIN_HINTS = (
    ".edu",
    ".edu.vn",
    ".ac.",
    ".gov",
    "admission",
    "admissions",
    "tuyensinh",
    "tuyen-sinh",
)


def _clean(value: str | None) -> str:
    return " ".join((value or "").split())


def _domain_score(url: str) -> int:
    host = urlparse(url or "").netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    score = 0
    for hint in OFFICIAL_DOMAIN_HINTS:
        if hint in host or hint in (url or "").lower():
            score += 1
    if host.endswith(".edu") or host.endswith(".edu.vn") or ".edu." in host:
        score += 2
    return score


def _extract_deadline(text: str) -> str | None:
    patterns = [
        r"(deadline[^.]{0,120})",
        r"(application deadline[^.]{0,120})",
        r"(admissions deadline[^.]{0,120})",
        r"(h[aạ]n n[oộ]p[^.]{0,120})",
        r"(h[aạ]n ch[oó]t[^.]{0,120})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return _clean(match.group(1))
    return None


def _extract_money(text: str) -> str | None:
    patterns = [
        r"((?:tuition|fee|hoc phi|h[oọ]c ph[ií])[^.]{0,140})",
        r"((?:USD|VND|\$)\s?[\d,.]+[^.]{0,80})",
        r"([\d,.]+\s?(?:USD|VND|dong|VN[DĐ])[^.]{0,80})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return _clean(match.group(1))
    return None


def _extract_scholarship(text: str) -> str | None:
    patterns = [
        r"((?:scholarship|financial aid)[^.]{0,140})",
        r"((?:h[oọ]c b[oổ]ng|h[oỗ] tr[oợ] t[aà]i ch[ií]nh)[^.]{0,140})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return _clean(match.group(1))
    return None


def _build_query(query: str, institution: str, program: str, year: str, country: str) -> str:
    parts = [_clean(institution), _clean(program), _clean(query), "admissions admission requirements tuition scholarship deadline official"]
    if year:
        parts.append(year)
    if country:
        parts.append(country)
    return " ".join(part for part in parts if part)


def admissions_lookup(
    query: str = "",
    institution: str = "",
    program: str = "",
    year: str = "",
    country: str = "",
    max_results: int = 5,
) -> dict[str, Any]:
    try:
        key = os.getenv("TAVILY_API_KEY")
        if not key:
            raise RuntimeError("Missing TAVILY_API_KEY env var")

        max_results = max(1, min(int(max_results or 5), 8))
        search_query = _build_query(query, institution, program, year, country)
        body: dict[str, Any] = {
            "query": search_query,
            "topic": "general",
            "max_results": max_results,
            "search_depth": "basic",
        }
        response = requests.post(
            "https://api.tavily.com/search",
            json=body,
            headers={"Authorization": f"Bearer {key}"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()

        raw_items = data.get("results", [])
        raw_items.sort(key=lambda item: (_domain_score(item.get("url", "")), item.get("score") or 0), reverse=True)

        items: list[dict[str, Any]] = []
        deadlines: list[str] = []
        tuition: list[str] = []
        scholarships: list[str] = []

        for item in raw_items:
            content = _clean(item.get("content"))
            title = _clean(item.get("title"))
            url = item.get("url", "")
            deadline = _extract_deadline(content)
            money = _extract_money(content)
            scholarship = _extract_scholarship(content)
            if deadline:
                deadlines.append(deadline)
            if money:
                tuition.append(money)
            if scholarship:
                scholarships.append(scholarship)
            items.append(
                {
                    "title": title,
                    "url": url,
                    "source": domain(url),
                    "summary": content,
                    "score": item.get("score"),
                    "official_score": _domain_score(url),
                    "deadline_hint": deadline,
                    "tuition_hint": money,
                    "scholarship_hint": scholarship,
                }
            )

        highlights = [
            "Prioritize official university admissions pages before blogs, social posts, or third-party aggregators.",
            "Always verify deadlines, tuition, and scholarship amounts on the linked official page before making decisions.",
        ]
        if institution:
            highlights.insert(0, f"Search focused on {institution}.")
        if program:
            highlights.insert(0, f"Program focus: {program}.")

        return {
            "tool": "admissions_lookup",
            "query": query,
            "institution": institution,
            "program": program,
            "year": year,
            "country": country,
            "search_query": search_query,
            "highlights": highlights,
            "deadlines": list(dict.fromkeys(deadlines))[:3],
            "tuition": list(dict.fromkeys(tuition))[:3],
            "scholarships": list(dict.fromkeys(scholarships))[:3],
            "items": items,
        }
    except Exception as exc:
        return err("admissions_lookup", exc)
