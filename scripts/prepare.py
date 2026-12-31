"""Prepare the publication snapshot and a TuGraph offline-import manifest."""

import csv, json, re, unicodedata, hashlib, subprocess
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "import"
SOURCES = {
    "pubs.csv": "https://raw.githubusercontent.com/rfordatascience/tidytuesday/main/data/2019/2019-05-14/nobel_winner_all_pubs.csv",
    "laureates.json": "https://api.nobelprize.org/2.1/laureates?limit=2000&nobelPrizeYear=1901&yearTo=2016",
}
CATS = {
    "Physics": "physics",
    "Chemistry": "chemistry",
    "Physiology or Medicine": "medicine",
}
ZH = {"physics": "物理学", "chemistry": "化学", "medicine": "生理学或医学"}


def load():
    OUT.mkdir(exist_ok=True, parents=True)
    for file, url in SOURCES.items():
        if not (DATA / file).exists():
            subprocess.run(
                ["curl", "-fsSL", "--retry", "3", url, "-o", str(DATA / file)],
                check=True,
            )
    with (DATA / "pubs.csv").open(encoding="latin1", newline="") as f:
        rows = [
            {k: (v.strip() if v.strip() != "NA" else "") for k, v in r.items()}
            for r in csv.DictReader(f)
        ]
    doc = json.loads((DATA / "laureates.json").read_text())
    assert len(doc["laureates"]) == doc["meta"]["count"]
    prizes = defaultdict(list)
    for p in doc["laureates"]:
        for a in p["nobelPrizes"]:
            c = CATS.get(a["category"]["en"])
            if c and int(a["awardYear"]) <= 2016:
                prizes[c, a["awardYear"]].append((p, a))
    return rows, prizes


def norm(name):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", name.lower()))


def candidates(r, prizes):
    short = re.split(r"[, .]", r["laureate_name"])[0]
    return [
        (p, a)
        for p, a in prizes[r["category"], r["prize_year"]]
        if len(norm(short)) >= 3
        and norm(short) in norm(p.get("fullName", p["knownName"])["en"])
    ]


# Disambiguated by full name, initials, prize year and category.
REVIEW = {
    "20117": "220",
    "20142": "193",
    "30005": "905",
    "30007": "904",
    "30157": "344",
    "30159": "343",
    "10042": "740",
    "10093": "110",
    "10185": "21",
    "10186": "20",
}
CN = dict(
    x.split(":")
    for x in """30130:沃森 30131:克里克 30129:威尔金斯 20077:克鲁格 10180:爱因斯坦 10137:李政道 10138:杨振宁 10053:朱棣文 20072:李远哲 10099:丁肇中 10049:崔琦 10018:高锟 20119:鲍林 20081:桑格 20114:桑格 10111:巴丁 10139:巴丁 10179:玻尔 10168:海森堡 10183:普朗克 10167:狄拉克 10166:薛定谔 10119:费曼 10010:希格斯 30157:格蒂·科里 30159:卡尔·科里 30005:爱德华·莫泽 30007:迈布里特·莫泽 20082:伯格 10185:劳伦斯·布拉格 10186:威廉·布拉格 20143:伊雷娜·约里奥-居里 20142:弗雷德里克·约里奥 10091:温伯格 10090:萨拉姆 10152:汤川秀树""".split()
)


def key(prefix, s):
    return prefix + hashlib.sha256(s.casefold().encode()).hexdigest()[:16]


def build():
    from itertools import combinations

    rows, g = load()
    people = {}
    papers = {}
    organizations = {}
    journals = {}
    awards = {}
    cross = {}
    links = defaultdict(dict)
    conflicts = defaultdict(set)

    def link(label, a, b, *fields):
        links[label][a, b] = fields

    for i, r in {x["laureate_id"]: x for x in rows}.items():
        cat, y = r["category"], r["prize_year"]
        matches = (
            [(p, a) for p, a in g[cat, y] if p["id"] == REVIEW[i]]
            if i in REVIEW
            else candidates(r, g)
        )
        if len(matches) != 1:
            raise ValueError(("unresolved", i, r["laureate_name"]))
        p, a = matches[0]
        pid = "s" + p["id"]
        aid = cat + y
        cross[i] = pid
        cn = "屠呦呦" if r["laureate_name"] == "youyou tu" else CN.get(i, "")
        name = p["knownName"]["en"]
        person = people.setdefault(
            pid,
            dict(
                id=pid,
                born=int(p["birth"]["date"][:4]),
                name=name,
                cn=cn,
                cat=cat,
                years=[],
                aliases=[],
                sources=[],
            ),
        )
        person["years"] = sorted(set(person["years"] + [int(y)]))
        person["sources"].append(i)
        person["aliases"] = sorted(
            set(
                person["aliases"]
                + [r["laureate_name"], p.get("fullName", p["knownName"])["en"]]
            )
        )
        awards[aid] = (y + " 年" + ZH[cat] + "奖", int(y))
        link(
            "WON",
            pid,
            aid,
            a.get("motivation", {}).get("en", ""),
            f"https://www.nobelprize.org/laureate/{p['id']}",
        )
        link("FIELD", aid, cat)
        for org in a.get("affiliations", []):
            nm = org.get("name", {}).get("en")
            if nm:
                oid = key("o", nm)
                organizations[oid] = (nm,)
                link("AT_AWARD", pid, oid + ":" + y, y)
    authors = defaultdict(dict)
    pairs = defaultdict(set)
    missing = 0
    for n, r in enumerate(rows, 2):
        if not r["paper_id"]:
            missing += 1
            continue
        sid = cross[r["laureate_id"]]
        pid = "p" + r["paper_id"]
        record = papers.setdefault(pid, dict(title="", pub_year="", doi="", journal=""))
        for col in record:
            if record[col] and r[col] and record[col] != r[col]:
                conflicts[col].add(pid)
            elif r[col]:
                record[col] = r[col]
        info = authors[pid].setdefault(sid, [[], set()])
        info[0].append(str(n))
        if r["is_prize_winning_paper"] == "YES":
            info[1].add(r["prize_year"])
        if r["affiliation"]:
            nm = r["affiliation"]
            oid = key("o", nm)
            organizations.setdefault(oid, (nm,))
            link("RECORDED_AT", sid, oid)
    article = {}
    counts = Counter()
    years = Counter()
    byjournal = Counter()
    for pid, r in papers.items():
        year = int(r["pub_year"] or 0) if pid not in conflicts["pub_year"] else 0
        article[pid] = (r["title"] or "题名缺失", year, r["doi"], r["journal"])
        if year and year < max(people[s]["born"] for s in authors[pid]):
            conflicts["prebirth"].add(pid)
            if len(authors[pid]) > 1:
                raise ValueError("时间异常的共同论文需要人工复核")
        elif year:
            years[year] += 1
        if r["journal"]:
            jid = key("j", r["journal"])
            journals[jid] = (r["journal"],)
            link("PUBLISHED_IN", pid, jid)
            byjournal[r["journal"]] += 1
        for sid, (lines, marked) in authors[pid].items():
            link("AUTHORED", sid, pid, ",".join(lines), ",".join(sorted(marked)))
            counts[sid] += 1
        for a, b in combinations(sorted(authors[pid]), 2):
            pairs[a, b].add(pid)
    for (a, b), ps in pairs.items():
        link("COAUTHOR", a, b, len(ps))
    for sid, p in people.items():
        p["total"] = counts[sid]
    manifest = {"schema": [], "files": []}
    stats = {"nodes": {}, "edges": {}}

    def export(label, fields, items, ends=None):
        props = [
            {
                "name": f.split(":")[0],
                "type": "INT32" if ":" in f else "STRING",
                "optional": True,
            }
            for f in fields.split()
        ]
        schema = {
            "label": label,
            "type": "EDGE" if ends else "VERTEX",
            "properties": props,
        }
        fname = label + ".csv"
        config = {
            "path": "/atlas/import/" + fname,
            "format": "CSV",
            "label": label,
            "header": 0,
        }
        if ends:
            schema["constraints"] = [ends]
            config.update(SRC_ID=ends[0], DST_ID=ends[1])
            columns = ["SRC_ID", "DST_ID"]
        else:
            schema["primary"] = "uid"
            props.insert(0, dict(name="uid", type="STRING", optional=False))
            columns = []
        config["columns"] = columns + [v["name"] for v in props]
        manifest["schema"].append(schema)
        manifest["files"].append(config)
        with (OUT / fname).open("w", encoding="utf8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            for k, vs in items.items():
                row = list(k if ends else (k,)) + list(vs)
                writer.writerow(
                    [
                        str(v).replace("\n", " ").replace("\r", " ").replace("\x00", "")
                        for v in row
                    ]
                )
        stats["edges" if ends else "nodes"][label] = len(items)

    export(
        "Scientist",
        "name cn cat total:int",
        {k: (p["name"], p["cn"], p["cat"], p["total"]) for k, p in people.items()},
    )
    export("Paper", "title yr:int doi journal", article)
    export("Institution", "name", organizations)
    export("Journal", "name", journals)
    export("Prize", "name yr:int", awards)
    export("Discipline", "name", {k: (v,) for k, v in ZH.items()})
    # Merge repeated affiliations across prize years without losing the year list.
    at = defaultdict(list)
    for (s, oy), (y,) in links["AT_AWARD"].items():
        at[s, oy.split(":")[0]].append(y)
    links["AT_AWARD"] = {k: (",".join(sorted(v)),) for k, v in at.items()}
    for label, s, t, props in [
        ("WON", "Scientist", "Prize", "motivation url"),
        ("FIELD", "Prize", "Discipline", ""),
        ("AT_AWARD", "Scientist", "Institution", "years"),
        ("RECORDED_AT", "Scientist", "Institution", ""),
        ("AUTHORED", "Scientist", "Paper", "rows marked"),
        ("PUBLISHED_IN", "Paper", "Journal", ""),
        ("COAUTHOR", "Scientist", "Scientist", "weight:int"),
    ]:
        export(label, props, links[label], [s, t])
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    stats.update(
        raw=len(rows),
        ids=len(cross),
        manual=len(REVIEW),
        skipped=missing,
        duplicates=len(rows) - missing - len(links["AUTHORED"]),
        conflicts={k: len(v) for k, v in conflicts.items()},
        trend=sorted(years.items()),
        journals=byjournal.most_common(10),
        categories=Counter(x["cat"] for x in people.values()),
        pairs=[
            (a, b, len(ps))
            for (a, b), ps in sorted(pairs.items(), key=lambda it: -len(it[1]))[:12]
        ],
        missing={k: sum(not x[k] for x in rows) for k in rows[0]},
        sources=SOURCES,
        sha256={
            k: hashlib.sha256((DATA / k).read_bytes()).hexdigest() for k in SOURCES
        },
    )
    for file, obj in [
        ("people", people),
        ("stats", stats),
        ("conflicts", {k: sorted(v) for k, v in conflicts.items()}),
        ("crosswalk", cross),
    ]:
        (DATA / (file + ".json")).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2)
        )
    print(
        {
            k: v
            for k, v in stats.items()
            if k not in ["trend", "journals", "sources", "sha256"]
        }
    )


if __name__ == "__main__":
    build()
