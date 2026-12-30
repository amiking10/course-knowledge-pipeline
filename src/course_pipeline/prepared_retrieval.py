"""Reusable local character TF-IDF index with page-linked evidence."""
from __future__ import annotations

import json
import re

from .core import Store
from .glossary import expand, vocabulary
from .retrieval import search_terms


def _excerpt(body: str, query: str, size: int = 600) -> str:
    """Return a contiguous source window, preferring the full query over one word."""
    if len(body) <= size:
        return body
    match = re.search(re.escape(query.strip()), body, re.IGNORECASE)
    if not match:
        for word in sorted(set(re.findall(r'\w{2,}', query)), key=lambda w: (-len(w), w)):
            match = re.search(r'\b' + re.escape(word) + r'\b', body, re.IGNORECASE)
            if match:
                break
    if not match or match.end() <= size:
        return body[:size]
    start = max(0, min(match.start() - max(0, size - len(match[0])) // 2, len(body) - size))
    return body[start:start + size]


class PreparedRetrievalIndex:
    def __init__(self, store: Store):
        self.store = store
        self.docs = store.conn.execute('''SELECT p.source_id,p.page_no,p.body,s.relative_path,s.sha256,p.flags
          FROM pages p JOIN sources s ON p.source_id=s.source_id
          WHERE s.state='active' AND s.last_parsed_hash=s.sha256
          ORDER BY s.relative_path,p.page_no''').fetchall()
        self.terms = vocabulary(row["body"] for row in self.docs)
        self.vectorizer = None
        self.matrix = None
        if self.docs and any(len(r['body'].strip()) >= 2 for r in self.docs):
            from sklearn.feature_extraction.text import TfidfVectorizer
            self.vectorizer = TfidfVectorizer(analyzer='char', ngram_range=(2, 5), min_df=1,
                                              max_features=60000, sublinear_tf=True, norm='l2')
            # L2-normalized vectors make a dot product equivalent to cosine.
            # Store by feature so each query only visits matching postings.
            self.matrix = self.vectorizer.fit_transform([r['body'] for r in self.docs]).T.tocsr()

    def search(self, query: str, limit: int = 10, lexical_weight: float = .65) -> list[dict]:
        if not 0 <= lexical_weight <= 1:
            raise ValueError('lexical_weight must be in [0,1]')
        if limit < 1 or not query.strip() or not self.docs:
            return []
        terms = search_terms(query)
        expanded = expand(terms, self.terms)
        similarities = {}
        if self.matrix is not None and lexical_weight < 1:
            scores = self.vectorizer.transform([expanded]) @ self.matrix
            similarities = dict(zip(scores.indices, scores.data))
        lexical_rows = self.store.search(expanded, max(limit * 5, 100)) if lexical_weight else []
        lexical_pos = {(r['source_id'], r['page_no']): i for i, r in enumerate(lexical_rows)}
        ranked = []
        for i, row in enumerate(self.docs):
            pos = lexical_pos.get((row['source_id'], row['page_no']))
            lexical = 1 / (1 + pos) if pos is not None else 0.
            score = lexical_weight * lexical + (1 - lexical_weight) * float(similarities.get(i, 0.))
            if score > 0:
                # self.docs is already ordered by source and page for ties.
                ranked.append((-round(score, 6), i))
        hits = []
        for negative_score, i in sorted(ranked)[:limit]:
            row = self.docs[i]
            hits.append({'source': row['relative_path'], 'source_id': row['source_id'],
                         'source_sha256': row['sha256'], 'page': row['page_no'],
                         'flags': json.loads(row['flags']), 'score': -negative_score,
                         'excerpt': _excerpt(row["body"], expanded if expanded != terms else query),
                         'provenance_status': 'machine_extracted_unverified'})
        return hits
