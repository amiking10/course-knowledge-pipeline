"""Select a source-backed exercise and adapt support to voluntary self-reports."""
from datetime import date

from .learner import prerequisites, priority, progress, prompt


def exercise_key(data, q):
    doc = next(d for d in data["documents"] if d["path"] == q["source"])
    return q["source"], doc["sha256"], q["number"], q["start"]


def event_key(row):
    if row.get("source"):
        return tuple(row[k] for k in ("source", "sha", "number", "page"))
    return None


def unresolved(events):
    """Retry each missed exercise independently of success on a different paper."""
    last = {}
    for row in events:
        last[event_key(row) or row["topic"]] = row
    return [row for row in last.values() if row["outcome"] != "Independent"]


def next_practice(data, events, edges, today):
    state = progress(events)
    topics = {t["name"]: t for t in data["topics"]}
    questions = {exercise_key(data, q): q for q in data["questions"] if q["role"] == "question"}
    due = sorted((r for r in unresolved(events) if r["topic"] in topics
                  and date.fromisoformat(r["day"]) < today and
                  (not event_key(r) or event_key(r) in questions)), key=lambda r: r["day"])
    ready = [t for t in topics.values() if state.get(t["name"], {}).get("due", today) <= today]
    candidates = [(topics[r["topic"]], questions.get(event_key(r)), "Retry a previous difficulty") for r in due]
    candidates.extend((t, None, "Scheduled review" if t["name"] in state else "New topic")
                      for t in sorted(ready, key=lambda t: priority(t, state, today)))
    for topic, retry, why in candidates:
        missing = [p for p in prerequisites(topic["name"], edges)
                   if p in topics and not state.get(p, {}).get("streak")]
        if not missing:
            break
        prior = missing[0]
        if state.get(prior, {}).get("due", today) <= today:
            why, topic, retry = "Checked prerequisite for " + topic["name"], topics[prior], None
            break
    else:
        return None
    name = topic["name"]
    item = state.get(name)
    level = ("Guided" if retry or (item and not item["streak"]) else
             "Exam" if item and item["streak"] >= 2 else "Practice")
    if not retry:
        used = {event_key(e): e["day"] for e in events if event_key(e)}
        matches = [(key, q) for key, q in questions.items() if name in q["topics"]
                   and used.get(key) != today.isoformat()]
        if matches:
            def rank(pair):
                key, q = pair
                points = q["points"] or 0
                return (key in used, used.get(key, ""), level == "Exam" and q["kind"] != "exam",
                        -points if level == "Exam" else points, key)
            retry = min(matches, key=rank)[1]
    return dict(topic=topic, question=retry, reason=why, level=level)


def practice_request(item, events):
    topic, q, level = item["topic"], item["question"], item["level"]
    if q:
        location = f'{q["source"]}, question {q["number"]}, original pages {q["start"]}–{q["end"]}'
        lines = [f'Practice {topic["name"]} using {location}.',
                 "Check the exact problem, figures and subparts. If unrelated, say so. Hide the solution."]
    else:
        lines = [prompt(topic, "Exam" if level == "Exam" else "Practice", progress(events).get(topic["name"])),
                 "Label any generated question as new. Do not attribute it to an exam."]
    lines.append({"Guided": "Ask for the first missing step. Wait, then offer one small hint at a time.",
                  "Practice": "Ask for my method and wait for an independent attempt before giving feedback.",
                  "Exam": "Set a time limit, give no hints and evaluate only after my attempt."}[level])
    return "\n".join(lines)
