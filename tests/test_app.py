import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.store import graph, usage
from src.atlas import answer
from uuid import uuid4

client = TestClient(app)


def test_read_only():
    for q in [
        "CREATE (a)",
        "MATCH (a) DELETE a",
        "MATCH (a) SET a.x = 1",
        "MATCH (a) RETURN a; CALL x()",
    ]:
        with pytest.raises(ValueError):
            graph.run(q)
    assert client.get("/api/graph", params={"ids": "s372' DELETE a"}).status_code == 422


def test_sessions():
    start = usage()
    sid = str(uuid4())

    def turn(q):
        return client.post(
            "/api/chat", json={"session": sid, "question": q, "model": False}
        ).json()

    assert turn("沃森和克里克的合著论文")["total"] == 6
    r = turn("其中哪些发表于他们获奖之前？")
    assert r["total"] == 5 and all(x["yr"] < 1962 for x in r["rows"])
    assert len(client.get("/api/chat/" + sid).json()) == 2
    assert client.get("/api/chat/" + str(uuid4())).json() == []
    assert usage() == start


def test_search_and_paths():
    assert client.get("/api/search?q=克里克").json()[0]["id"] == "s372"
    r = client.get("/api/graph?ids=s373,s259&kind=path").json()
    assert r["total"] == 2 and {x["id"] for x in r["nodes"]} == {"s373", "s372", "s259"}
    assert client.get("/api/analytics").json()["cross"]["total"] == 115
    assert client.get("/api/stats").json()["nodes"]["Paper"] == 89942


def test_generation_guard(monkeypatch):
    import src.atlas as engine

    def fake(msg, purpose):
        return (
            '{"intent":"papers","period":"all","names":[],"follow":false}'
            if purpose == "plan"
            else "不存在的引文[50]"
        )

    monkeypatch.setattr(engine, "llm", fake)
    r = answer("沃森和克里克共同发表的论文", {})
    assert r["answer"] == r["summary"] and r["total"] == 6
