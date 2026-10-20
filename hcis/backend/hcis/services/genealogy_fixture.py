"""Pure genealogy logic shared by the pipeline and the golden corpus."""
from __future__ import annotations


def independent_clusters(sources: list[str], relations: list[list]) -> int:
    """Count independent witnesses: sources chained by dependence collapse into
    one cluster, so B copying A does not double the evidence (docs/06 §3).

    ``relations`` entries are ``[from_id, RELATION_TYPE, to_id]``.
    """
    parent = {source: source for source in sources}

    def find(item: str) -> str:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for entry in relations or []:
        if len(entry) != 3:
            continue
        source, relation_type, target = entry
        if source not in parent or target not in parent:
            continue
        if relation_type in DEPENDENT_RELATIONS:
            parent[find(target)] = find(source)
    return len({find(source) for source in sources})


DEPENDENT_RELATIONS = {"COPIES", "DERIVES_FROM", "EDITS", "ABRIDGES", "REPRINTS", "TRANSLATES",
                       "CITES", "POSSIBLY_DEPENDS_ON"}
