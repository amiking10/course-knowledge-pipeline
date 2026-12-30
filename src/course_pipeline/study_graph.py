"""Typed, page-cited links from the saved course. Only checked links govern study order."""
import re


def normalize(value):
    return re.sub(r"\s+", " ", value).strip(" .:;").casefold()


def neighborhood(data, checked, topic):
    names = {t["name"]: t for t in data["topics"]}
    aliases = {normalize(t): t for t in names}
    for name, variants in data["glossary"].items():
        if name in names:
            for word in variants:
                aliases[normalize(word)] = name
    rows = []

    def connect(a, b, role, inverse, source, page, status, edge=None):
        if a == b or topic not in (a, b) or not a or not b:
            return
        other, relation = (b, role) if topic == a else (a, inverse)
        rows.append(dict(other=other, relation=relation, source=source, page=page,
                         status=status, edge=edge))

    for edge in checked:
        prior, target, source, page, _ = edge
        connect(target, prior, "Requires", "Precedes", source, page, "Checked", edge)
    for rel in data["relations"]:
        left = aliases.get(normalize(rel["left"]), rel["left"])
        right = aliases.get(normalize(rel["right"]), rel["right"])
        implication = rel["relation"].casefold() in ("implies", "גורר את")
        connect(left, right, "Implies" if implication else "Requires",
                "Implied by" if implication else "Precedes", rel["source"], rel["page"], "Text candidate")
    # Relatedness is symmetric. Prefer specific overlaps to frequent boilerplate.
    refs = {name: set(map(tuple, t["refs"])) for name, t in names.items()}
    anchor = refs.get(topic, set())
    ranked = []
    for name, pages in refs.items():
        common = anchor & pages
        if name == topic or not common or any(r["other"] == name for r in rows):
            continue
        ranked.append((-len(common) / len(anchor | pages), name, min(common), len(common)))
    for _, name, (source, page), count in sorted(ranked)[:10]:
        connect(topic, name, "Related", "Related", source, page, f"{count} shared pages")
    return rows
