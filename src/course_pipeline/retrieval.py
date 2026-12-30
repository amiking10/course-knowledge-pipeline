"""Offline lexical + character-ngram semantic-like retrieval.

Character TF-IDF is only an approximate text-similarity fallback, NOT neural
embeddings. It works without a network; optional embeddings are future work.
"""
from __future__ import annotations
import re

from .core import Store

# This is a controlled *optional* bilingual vocabulary, not an AI translation.
# OS terms are opt-in; never expand other courses with them by default.
OS_SYNONYMS = {
    "interrupt": "פסיקה interrupts", "exception": "חריגה exceptions",
    "process": "תהליך processes", "program": "תוכנית",
    "operating system": "מערכת הפעלה", "system call": "קריאת מערכת",
    "scheduler": "מזמן זימון", "scheduling": "זימון",
    "context switch": "החלפת הקשר", "waiting": "המתנה",
    "signal": "איתות סיגנל", "kernel": "גרעין",
    "zombie": "זומבי", "fork": "fork", "policy": "מדיניות",
    "mechanism": "מנגנון", "memory": "זיכרון",
}

def expand_query(query: str, synonyms: dict[str, str] | None = None) -> str:
    # No OS-specific expansion for unrelated courses. Callers may opt in.
    lower=query.lower()
    additions=[v for k,v in (synonyms or {}).items() if k in lower]
    return query+" "+" ".join(additions) if additions else query


_QUESTION_WORDS = frozenset(
    'מה איך כיצד מתי מדוע למה באילו ואיך וכיצד קורה ההבדל בין לבין את הוא'.split()
)


def search_terms(query: str) -> str:
    """Reduce question boilerplate without changing the course text or the user's question."""
    # FTS5 otherwise treats a Hebrew prefix joined by maqaf as part of a phrase.
    text = re.sub(r'(?<!\w)[ובכלמשה]{1,3}[-־](?=[A-Za-z])', '', query)
    if not re.search('[א-ת]', text) or len(text.split()) < 3:
        return text
    words = [word for word in text.split() if word.strip('?,.') not in _QUESTION_WORDS]
    if len(words) < 2:
        return text
    # Avoid extra matches on generic Hebrew words when a technical identifier is present.
    if re.search('[A-Za-z]', text):
        return ' '.join(words)
    # Keep the original form, adding a possible variant like בהחלפת -> החלפת.
    variants = [w[1:] for w in words if re.fullmatch('[בכלמ]ה[א-ת]{3,}', w)]
    return ' '.join(words + variants)


def hybrid_search(store: Store, query: str, limit: int = 10, lexical_weight: float = .65) -> list[dict]:
    if not 0 <= lexical_weight <= 1:
        raise ValueError('lexical_weight must be in [0,1]')
    if limit < 1 or not query.strip():
        return []
    # Preserve the legacy result keys while sharing the prepared ranking code.
    from .prepared_retrieval import PreparedRetrievalIndex

    hits = PreparedRetrievalIndex(store).search(query, limit, lexical_weight)
    keys = ('source', 'source_id', 'page', 'score', 'excerpt')
    return [{key: hit[key] for key in keys} for hit in hits]
