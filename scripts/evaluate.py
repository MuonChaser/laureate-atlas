"""Independent recomputation from the source rows and the reviewed identity map."""

import json, csv
from collections import defaultdict, deque
from itertools import combinations
from src.store import DATA, ROOT, STATS, PEOPLE, graph
from src.atlas import answer


def evaluate():
    byid = defaultdict(set)
    authors = defaultdict(set)
    years = defaultdict(set)
    marks = defaultdict(set)
    cross = json.loads((DATA / "crosswalk.json").read_text())
    with (DATA / "pubs.csv").open(encoding="latin1") as f:
        for r in csv.DictReader(f):
            p = r["paper_id"]
            s = cross[r["laureate_id"]]
            if p == "NA":
                continue
            authors[p].add(s)
            byid[s].add(p)
            if r["pub_year"].isdigit():
                years[p].add(int(r["pub_year"]))
            if r["is_prize_winning_paper"] == "YES":
                marks[s].add(p)
    official = json.loads((DATA / "laureates.json").read_text())
    born = {
        "s" + x["id"]: int(x["birth"]["date"][:4])
        for x in official["laureates"]
        if "s" + x["id"] in PEOPLE
    }
    for s in byid:
        byid[s] = {p for p in byid[s] if len(years[p]) != 1 or max(years[p]) >= born[s]}
    adj = defaultdict(set)
    for people in authors.values():
        for a, b in combinations(people, 2):
            adj[a].add(b)
            adj[b].add(a)

    def path(a, b):
        dist = {a: 0}
        todo = deque([a])
        while todo:
            n = todo.popleft()
            for v in adj[n] - dist.keys():
                dist[v] = dist[n] + 1
                todo.append(v)
        return dist.get(b, 0)

    checks = []

    def check(q, k, expected, previous=None, valid=lambda r: True):
        r = answer(q, previous or {}, False)
        checks.append(
            dict(
                question=q,
                kind=k,
                expected=expected,
                actual=r["total"],
                passed=r["kind"] == k and r["total"] == expected and valid(r),
            )
        )
        return r

    for s in ["s373", "s372", "s26", "s68", "s69", "s918", "s66", "s222"]:
        n = PEOPLE[s]["cn"]
        check(
            n + "发表过哪些论文？",
            "papers",
            len(byid[s]),
            valid=lambda r: (
                r["ids"] == [s] and all(t["uid"][1:] in byid[s] for t in r["rows"])
            ),
        )
        check(
            n + "的合作者有哪些？",
            "partners",
            len(adj[s]),
            valid=lambda r: all(t["dst"] in adj[s] for t in r["rows"]),
        )
        check(
            n + "获得过哪些奖？",
            "prizes",
            len(PEOPLE[s]["years"]),
            valid=lambda r: sorted(t["yr"] for t in r["rows"]) == PEOPLE[s]["years"],
        )
    for a, b in [("s373", "s372"), ("s68", "s69"), ("s373", "s259"), ("s918", "s26")]:
        n = "和".join(PEOPLE[s]["cn"] for s in (a, b))
        papers = byid[a] & byid[b]
        prev = check(
            n + "合著了哪些论文？",
            "papers",
            len(papers),
            valid=lambda r: all(t["uid"][1:] in papers for t in r["rows"]),
        )
        before = {
            p
            for p in papers
            if len(years[p]) == 1
            and max(years[p]) < min(PEOPLE[a]["years"] + PEOPLE[b]["years"])
        }
        check(
            "其中哪些发表于获奖之前？",
            "papers",
            len(before),
            prev,
            lambda r: (
                set(r["ids"]) == {a, b}
                and all(t["uid"][1:] in before for t in r["rows"])
            ),
        )
        check(n + "之间的合作路径", "path", path(a, b))
        check(n + "的共同合作者", "intersect", 2 * len(adj[a] & adj[b]))
    cross_pairs = (
        sum(PEOPLE[a]["cat"] != PEOPLE[b]["cat"] for a in adj for b in adj[a]) // 2
    )
    check("谁有跨学科合作？", "cross", cross_pairs)
    check("合著数量排名", "top", sum(map(len, adj.values())) // 2)
    check("沃森和克里克1953年发表的论文", "papers", 3)
    check("爱因斯坦的获奖相关论文", "papers", len(marks["s26"]))
    check("桑格获奖时所在机构", "institutions", 2)
    check("爱因斯坦获奖前后论文对比", "compare", len(byid["s26"]))
    check("查一下火星今天的天气", "unknown", 0)
    check("莫泽发表过哪些论文？", "papers", 0, valid=lambda r: not r["queries"])
    counts = {}
    for group in ("nodes", "edges"):
        for label, expected in STATS[group].items():
            query = (
                "MATCH "
                + (f"(n:{label})" if group == "nodes" else f"()-[n:{label}]->()")
                + " RETURN count(n) AS n"
            )
            counts[label] = graph.run(query)[0]["n"]
    out = {
        "total": len(checks),
        "passed": sum(c["passed"] for c in checks),
        "checked": counts == {**STATS["nodes"], **STATS["edges"]},
        "counts": counts,
        "tests": checks,
    }
    for f in (DATA / "evaluation.json", ROOT / "docs" / "evaluation.json"):
        f.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(out["passed"], out["total"], out["checked"], counts)
    print([r for r in checks if not r["passed"]])
    assert out["checked"] and out["passed"] == out["total"]


if __name__ == "__main__":
    evaluate()
