from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from .store import graph, ROOT, DB, DATA, MODEL, PEOPLE, STATS, usage
from .atlas import answer, result, search
import sqlite3, json, httpx

app = FastAPI(title="Laureate Atlas", version="1.0")


class Context(BaseModel):
    ids: list[str] = Field(max_length=2)
    kind: str = Field(max_length=32)


class Chat(BaseModel):
    context: Context | None = None
    session: str = Field(pattern="^[a-zA-Z0-9-]{6,64}$")
    question: str = Field(min_length=1, max_length=350)
    model: bool = True


@app.exception_handler(httpx.HTTPError)
def unavailable(req, exc):
    return JSONResponse(
        status_code=503,
        content={"detail": "TuGraph 连接或查询失败，请检查数据库与 SSH 隧道。"},
    )


@app.get("/api/verify")
def verify():
    checks = []
    for part in ("nodes", "edges"):
        for label, expected in STATS[part].items():
            pattern = f"(n:{label})" if part == "nodes" else f"()-[n:{label}]->()"
            q = f"MATCH {pattern} RETURN count(n) AS n"
            checks.append(
                dict(
                    label=label, query=q, expected=expected, actual=graph.run(q)[0]["n"]
                )
            )
    return checks


@app.get("/api/stats")
def stats():
    return {
        **STATS,
        "model": MODEL,
        "calls": usage(),
        "evaluation": json.loads((DATA / "evaluation.json").read_text())
        if (DATA / "evaluation.json").exists()
        else None,
    }


@app.get("/api/search")
def lookup(q: str = Query("", max_length=120)):
    return search(q)[:25] if q else list(PEOPLE.values())


@app.get("/api/graph")
def explore(
    kind: str = "partners",
    ids: str = "s373",
    period: str = "all",
    year: int | None = None,
):
    if len(ids.split(",")) > 2:
        raise HTTPException(422, "最多选择两位科学家")
    try:
        return result(kind, ids.split(",") if ids else [], period, year)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/api/analytics")
def analytics():
    return {"top": result("top", []), "cross": result("cross", [])}


@app.get("/api/chat/{session}")
def history(session: str):
    with sqlite3.connect(DB) as c:
        records = c.execute(
            "SELECT payload FROM turns WHERE session=? ORDER BY id DESC LIMIT 25",
            (session,),
        ).fetchall()
    return [json.loads(x[0]) for x in records[::-1]]


@app.post("/api/chat")
def chat(body: Chat):
    prev = history(body.session)
    ctx = prev[-1] if prev else {}
    if body.context and all(i in PEOPLE for i in body.context.ids):
        ctx = body.context.model_dump()
    r = answer(body.question, ctx, body.model)
    with sqlite3.connect(DB) as c:
        c.execute(
            "INSERT INTO turns(session,request,payload) VALUES(?,?,?)",
            (body.session, body.question, json.dumps(r, ensure_ascii=False)),
        )
    return r


if (ROOT / "web/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="site")
