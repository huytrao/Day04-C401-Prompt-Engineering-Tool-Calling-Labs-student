from collections import Counter
from typing import Any, Dict


def wordcount(text: str, top_k: int = 5) -> Dict[str, Any]:
    """Return word count and top_k most common words.

    Args:
        text: input string
        top_k: number of top words to return

    Returns:
        dict with keys 'count' and 'top_words'
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    tokens = [w.strip(".,!?:;\"'()[]{}<>-") .lower() for w in text.split()]
    tokens = [t for t in tokens if t]
    total = len(tokens)
    top = Counter(tokens).most_common(top_k)
    return {"count": total, "top_words": [{"word": w, "count": c} for w, c in top]}
