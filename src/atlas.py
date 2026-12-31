"""Bounded Text2Cypher: resolve known identities, compile a read-only graph pattern."""

from .store import CATS, PEOPLE, graph, llm
from collections import Counter, deque, defaultdict
import json, re, unicodedata


def name(s):
    return PEOPLE[s]["cn"] or PEOPLE[s]["name"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if c.isalnum())


def search(term):
    word = norm(term)
    if not word:
        return []
    return [
        p
        for p in PEOPLE.values()
        if any(word in norm(v) for v in [p["cn"], p["name"], *p["aliases"]])
    ]


def extract(q):
    found = []
    for sid, p in PEOPLE.items():
        for alias in [p["cn"], p["name"], *p["aliases"]]:
            if alias and (i := q.lower().find(alias.lower())) >= 0:
                found.append((i, -len(alias), sid))
    ids = []
    end = 0
    for i, l, s in sorted(found):
        if i >= end and s not in ids:
            ids.append(s)
            end = i - l
    return ids


TYPES = {
    "papers": "论文",
    "partners": "合作者",
    "intersect": "共同合作者",
    "prizes": "奖项",
    "institutions": "获奖机构",
    "compare": "获奖前后",
    "cross": "跨学科合作",
    "top": "合作排名",
    "path": "合作路径",
    "unknown": "暂不支持",
}
PERIOD = {
    "all": "全部年份",
    "before": "获奖前",
    "after": "获奖后",
    "during": "获奖当年",
    "marked": "获奖相关",
}


def rules(q):
    for pat, t in [
        ("跨学科|不同学科", "cross"),
        ("排名|最多|排行", "top"),
        ("路径|几跳|间接", "path"),
        ("共同合作者|共同的合作者", "intersect"),
        ("合作过|合作者|合作伙伴|和谁|还与谁|与哪些", "partners"),
        ("前后|比较|对比", "compare"),
        ("机构|单位|任职", "institutions"),
        ("论文|发表|合著|其中|文章|文献|哪几篇", "papers"),
        ("奖|授予", "prizes"),
    ]:
        if re.search(pat, q):
            return t
    return "unknown"


def parse(question, previous, use_model):
    ids = extract(question)
    kind = rules(question)
    follow = bool(
        re.search(
            "他们|其中|这些|那[么些]|上[述面]|这两|他还|她还|^那|^还|^他|^她|当时",
            question,
        )
    )
    period = next(
        (
            k
            for k, x in [
                ("marked", "获奖相关|获奖论文|与获奖相关"),
                ("before", "获奖前(?!后)|之前|获奖以前"),
                ("after", "获奖后|之后"),
                ("during", "当年"),
            ]
            if re.search(x, question)
        ),
        "all",
    )
    engine = "规则解析"
    if use_model:
        spec = {
            "intent": list(TYPES),
            "period": list(PERIOD),
            "names": "只填本句明确提到的科学家英文全名数组",
            "follow": "是否追问 true/false",
        }
        prompt = (
            "你是诺奖图谱 Text2Cypher 查询规划器。只输出 JSON 对象，intent 和 period 选一，未指定时间用 all。论文列表或筛选用 papers，获奖前后对比用 compare，其他领域用 unknown。"
            + json.dumps(spec, ensure_ascii=False)
        )
        try:
            reply = llm(
                [
                    {"role": "system", "content": prompt},
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "本句": question,
                                "上轮类型": previous.get("kind"),
                                "上轮人物": [
                                    PEOPLE[i]["name"] for i in previous.get("ids", [])
                                ],
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
                "plan",
            )
            obj = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
            if obj["intent"] not in TYPES or obj["period"] not in PERIOD:
                raise ValueError()
            kind = obj["intent"]
            period = obj["period"]
            follow = follow or obj.get("follow") is True
            if not ids and not follow:
                for n in obj.get("names", []):
                    hits = search(n)
                    if len(hits) == 1:
                        ids.append(hits[0]["id"])
            engine = "DeepSeek Flash"
        except Exception:
            engine = "规则解析（模型不可用）"
    if follow and not extract(question) and previous.get("ids"):
        ids = list(previous["ids"])
    if kind in ("cross", "top"):
        ids = []
    if len(ids) > 2:
        kind = "unknown"
        ids = []
    return kind, ids, period, engine


def result(kind, ids, period="all", year=None):
    if kind not in TYPES or period not in PERIOD or any(i not in PEOPLE for i in ids):
        raise ValueError("参数无效")
    if year is not None and not 1800 <= int(year) <= 2100:
        raise ValueError("年份无效")
    ids = list(dict.fromkeys(ids))
    nodes = {}
    edges = {}
    queries = []
    rows = []
    summary = ""
    total = 0

    def run(q):
        queries.append(q)
        return graph.run(q)

    def node(i):
        p = PEOPLE[i]
        nodes[i] = dict(
            id=i,
            label=name(i),
            type="scientist",
            detail=p["name"] + " · " + CATS[p["cat"]],
            years=p["years"],
        )

    def edge(a, b, label):
        edges[a, b] = dict(source=a, target=b, label=label)

    def base(i):
        return "(a:Scientist {uid:'" + i + "'})"

    for i in ids:
        node(i)
    if (
        kind == "unknown"
        or (kind not in ["top", "cross"] and not ids)
        or (kind in ["path", "intersect"] and len(ids) != 2)
    ):
        summary = (
            "请指定两位库内科学家。"
            if kind in ["path", "intersect"]
            else "缺少可核验的图谱证据。请使用库内科学家的姓名，或先在图谱探索中选择人物。"
        )
    elif kind in ["papers", "compare"]:
        match = "MATCH " + base(ids[0]) + "-[e:AUTHORED]->(p:Paper)"
        extra = ""
        if len(ids) == 2:
            match += "<-[f:AUTHORED]-(b:Scientist {uid:'" + ids[1] + "'})"
            extra = ",f.rows AS otherSeq,f.marked AS otherMark"
        cond = []
        years = [PEOPLE[i]["years"][0] for i in ids]
        if year:
            cond.append("p.yr = " + str(int(year)))
        if period == "before":
            cond.extend(["p.yr > 0", "p.yr < " + str(min(years))])
        if period == "after":
            cond.append("p.yr > " + str(max(years)))
        if period == "during":
            cond.append("p.yr = " + str(min(years)))
        if period == "marked":
            cond.append(
                "(e.marked IS NOT NULL"
                + (" OR f.marked IS NOT NULL" if len(ids) == 2 else "")
                + ")"
            )
        if cond:
            match += " WHERE " + " AND ".join(cond)
        raw = run(
            match
            + " RETURN p.uid AS uid,p.title AS title,p.yr AS yr,p.journal AS journal,p.doi AS doi,e.rows AS seq,e.marked AS marked"
            + extra
            + " ORDER BY yr ASC,uid ASC LIMIT 5000"
        )
        # Keep questionable records in storage, exclude from personal evidence.
        born = max(PEOPLE[s]["born"] for s in ids)
        raw = [r for r in raw if not r["yr"] or r["yr"] >= born]
        total = len(raw)
        names = "与".join(map(name, ids))
        summary = (
            f"按论文 ID 去重，库内检索到{names}的"
            + ("" if period == "all" else PERIOD[period])
            + ("合著" if len(ids) > 1 else "")
            + f"论文 {total} 篇。"
        )
        if period in ["before", "after", "during"]:
            summary += " 以各自首次获奖年份为界。"
        if kind == "compare":
            summary = ""
            for i, y in zip(ids, years):
                dates = [r["yr"] for r in raw if r["yr"]]
                before = sum(d < y for d in dates)
                after = sum(d > y for d in dates)

                def avg(n, span):
                    return f"，年均 {n / span:.2f} 篇" if span > 0 else ""

                summary += f"{name(i)}以首次获奖的 {y} 年为界，获奖前 {before} 篇{avg(before, y - min(dates, default=y))}，当年 {dates.count(y)} 篇，获奖后 {after} 篇{avg(after, max(dates, default=y) - y)}。"
            summary += "按检索结果首末发表年计算，含区间内空年，缺失年份不参与。"
        if total > 12:
            summary += " 下方展示前 12 条记录。"
        for r in raw[:12]:
            r.update(
                kind="paper",
                authors=names,
                url="https://doi.org/" + r["doi"] if r["doi"] else "",
            )
            rows.append(r)
            nodes[r["uid"]] = dict(
                id=r["uid"], label=r["title"], type="paper", detail=r["journal"], **r
            )
            for s in ids:
                edge(s, r["uid"], "署名")
    elif kind in ["prizes", "institutions"]:
        for s in ids:
            if kind == "prizes":
                q = (
                    "MATCH "
                    + base(s)
                    + "-[w:WON]->(p:Prize)-[:FIELD]->(d:Discipline) RETURN p.uid AS uid,p.name AS title,p.yr AS yr,w.motivation AS detail,w.url AS url ORDER BY yr"
                )
            else:
                q = (
                    "MATCH "
                    + base(s)
                    + "-[w:AT_AWARD]->(p:Institution) RETURN p.uid AS uid,p.name AS title,w.years AS yr"
                )
            for r in run(q):
                if year and str(year) not in str(r["yr"]).split(","):
                    continue
                r.update(kind=kind, authors=name(s))
                r.setdefault("url", "https://www.nobelprize.org/laureate/" + s[1:])
                rows.append(r)
                nodes[r["uid"]] = dict(id=r["uid"], label=r["title"], type=kind, **r)
                edge(s, r["uid"], TYPES[kind])
        total = len(rows)
        summary = "；".join(
            r["authors"]
            + " · "
            + ("" if kind == "prizes" else str(r["yr"]) + " · ")
            + r["title"]
            for r in rows
        )
    else:
        if kind in ("top", "cross", "path"):
            q = "MATCH (a:Scientist)-[r:COAUTHOR]->(b:Scientist) "
            if kind == "cross":
                q += "WHERE a.cat <> b.cat "
            raw = run(
                q
                + "RETURN a.uid AS src,b.uid AS dst,r.weight AS weight ORDER BY weight DESC LIMIT 1000"
            )
            if kind == "path":
                adj = defaultdict(list)
                for r in raw:
                    for a, b in [(r["src"], r["dst"]), (r["dst"], r["src"])]:
                        adj[a].append((b, r))
                todo = deque([(ids[0], [])])
                seen = set(ids[:1])
                raw = []
                while todo:
                    curr, steps = todo.popleft()
                    if curr == ids[1]:
                        raw = steps
                        break
                    for nxt, r in adj[curr]:
                        if nxt not in seen:
                            todo.append((nxt, steps + [r]))
                            seen.add(nxt)
        else:
            raw = []
            for s in ids:
                raw.extend(
                    run(
                        "MATCH "
                        + base(s)
                        + "-[r:COAUTHOR]-(b:Scientist) RETURN a.uid AS src,b.uid AS dst,r.weight AS weight ORDER BY weight DESC"
                    )
                )
            if len(ids) == 2:
                counts = Counter(r["dst"] for r in raw)
                raw = [
                    r
                    for r in raw
                    if r["dst"] not in ids
                    and (kind != "intersect" or counts[r["dst"]] == 2)
                ]
        total = len(raw)
        if kind == "partners" and len(ids) == 2:
            raw.sort(key=lambda item: -item["weight"])
            first = [next((r for r in raw if r["src"] == i), None) for i in ids]
            raw = [r for r in first if r] + [r for r in raw if r not in first]
        for r in raw[:12]:
            a, b = r["src"], r["dst"]
            node(a)
            node(b)
            edge(a, b, str(r["weight"]) + " 篇")
            rows.append(
                dict(
                    r,
                    kind="pair",
                    title=name(a) + " × " + name(b),
                    detail=f"{r['weight']} 篇合著论文",
                    authors=CATS[PEOPLE[a]["cat"]] + " / " + CATS[PEOPLE[b]["cat"]],
                )
            )
        summary = (
            f"最短合作路径共 {total} 跳。"
            if kind == "path"
            else f"检索到 {total} 条{TYPES[kind]}关系。"
        )
        if total > 12:
            summary += " 展示前 12 条。"
        if rows:
            summary += " " + "；".join(
                r["title"] + " · " + r["detail"] for r in rows[:3]
            )
    if not rows and queries:
        summary = "当前数据范围内没有匹配记录，无法据此推断现实中不存在相关成果或关系。"
    return dict(
        kind=kind,
        ids=ids,
        period=period,
        year=year,
        summary=summary,
        answer=summary,
        total=total,
        rows=rows,
        queries=queries,
        nodes=list(nodes.values()),
        edges=list(edges.values()),
        engine="TuGraph",
    )


def answer(q, previous, use_model=True):
    kind, ids, period, engine = parse(q, previous, use_model)
    y = re.search(r"(?<!\d)(18\d\d|19\d\d|20\d\d)\s*年?", q)
    if kind == "compare":
        period = "all"
        y = None
    if kind == "partners" and ("共同合作者" in q or "共同的合作者" in q):
        kind = "intersect"
    r = result(kind, ids, period, int(y.group(1)) if y else None)
    r.update(engine=engine, question=q)
    if not r["rows"] or not engine.startswith("DeepSeek"):
        return r
    facts = {k: r[k] for k in ["summary", "rows", "total", "question"]}
    facts["first_prizes"] = {name(s): PEOPLE[s]["years"][0] for s in ids}
    facts["rows"] = [
        {
            k: v
            for k, v in row.items()
            if k in ["title", "yr", "journal", "authors", "detail", "weight"]
        }
        for row in r["rows"]
    ]
    prompt = "若涉及两个人，必须包含两位名字并区分各自合作。仅用下列图谱证据回答用户问题。用自然简明的中文，最多120字，不用Markdown。引用第几条证据就附上[1]等序号，序号按rows从1开始。概括总数，点出有用的年份或期刊，不需要逐篇列举。只说数据库收录，不得声称是真实世界的全部。论文标记不代表官方获奖理由。"
    try:
        text = llm(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(facts, ensure_ascii=False)},
            ],
            "answer",
        )
        refs = [int(v) for v in re.findall(r"\[(\d+)\]", text)]
        if not text or not refs or not all(1 <= i <= len(r["rows"]) for i in refs):
            raise ValueError()
        if (
            kind == "partners"
            and len(ids) == 2
            and not all(name(i) in text for i in ids)
        ):
            raise ValueError()
        if any(
            n not in json.dumps(facts, ensure_ascii=False)
            for n in re.findall(r"(?<![0-9])(?:18|19|20)[0-9]{2}(?![0-9])", text)
        ):
            raise ValueError()
        r["answer"] = text
    except Exception as exc:
        print("LLM output fallback", type(exc).__name__, flush=True)
        r["engine"] = "DeepSeek 解析 · 图谱摘要"
    return r
