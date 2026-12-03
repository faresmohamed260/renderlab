"""Dependency-aware case grouping, adapted from Freefield lab/lab_modal.py (MIT, b9540bc7)."""
from core import in_run_order, reads


def with_dependencies(cases, selected):
    by_id = {c["id"]: c for c in cases}
    if not selected <= by_id.keys():
        raise ValueError("Unknown qualification case")
    todo, seen = list(selected), set()
    while todo:
        cid = todo.pop()
        if cid in seen:
            continue
        seen.add(cid)
        todo.extend(reads(by_id[cid]))
    return in_run_order([c for c in cases if c["id"] in seen])


def split_cases(cases, selected, count):
    """Group cases sharing any upstream reference, then balance independent groups."""
    if count < 1:
        raise ValueError("At least one shard required")
    by_id = {c["id"]: c for c in cases}
    if not selected <= by_id.keys():
        raise ValueError("Unknown qualification case")

    def sources(cid):
        found, todo = set(), [cid]
        while todo:
            for source in reads(by_id[todo.pop()]):
                if source in by_id and source not in found:
                    found.add(source)
                    todo.append(source)
        return found

    groups = []
    for case in cases:
        cid = case["id"]
        if cid not in selected:
            continue
        touching, chosen = {cid} | sources(cid), [cid]
        for group in [group for group in groups if group[0] & touching]:
            groups.remove(group)
            touching |= group[0]
            chosen = group[1] + chosen
        groups.append((touching, chosen))
    bins = [[] for _ in range(min(count, len(groups)))]
    for _, chosen in sorted(groups, key=lambda group: -len(group[1])):
        min(bins, key=len).extend(chosen)
    return [with_dependencies(cases, set(bin)) for bin in bins if bin]

