import json, os, re, sqlite3, time
from pathlib import Path
from threading import Lock
import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
PEOPLE = json.loads((DATA / "people.json").read_text())
STATS = json.loads((DATA / "stats.json").read_text())
CATS = {"medicine": "生理学或医学", "physics": "物理学", "chemistry": "化学"}
MODEL = os.getenv("ATLAS_MODEL", "deepseek-v4.1-flash")
DB = DATA / "sessions.sqlite"


def init():
    with sqlite3.connect(DB) as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, ts REAL, purpose TEXT)"
        )
        c.execute(
            "CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY, session TEXT, request TEXT, payload TEXT)"
        )


init()


def usage():
    with sqlite3.connect(DB) as c:
        return c.execute("SELECT COUNT(*) FROM calls").fetchone()[0]


def llm(messages, purpose):
    key = os.environ.get("ATLAS_API_KEY")
    if not key:
        raise ValueError("未配置模型密钥")
    url = os.getenv("ATLAS_BASE_URL", "https://15token.win/v1")
    if url.rstrip("/") != "https://15token.win/v1":
        raise ValueError("未授权的模型地址")
    with sqlite3.connect(DB) as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT COUNT(*) FROM calls").fetchone()[0] >= 20:
            raise ValueError("演示调用额度已用完")
        c.execute("INSERT INTO calls(ts,purpose) VALUES (?,?)", (time.time(), purpose))
    r = httpx.post(
        url.rstrip("/") + "/chat/completions",
        headers={"Authorization": "Bearer " + key},
        json={
            "model": MODEL,
            "messages": messages,
            "max_tokens": 800,
            "temperature": 0.1,
            "thinking": {"type": "disabled"},
        },
        timeout=100,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


class Graph:
    def __init__(self):
        self.client = httpx.Client(
            base_url=os.getenv("TUGRAPH_URL", "http://127.0.0.1:27070"),
            timeout=15,
            trust_env=False,
        )
        self.auth = Lock()
        self.token = None

    def login(self):
        with self.auth:
            r = self.client.post(
                "/login",
                json={
                    "user": os.getenv("TUGRAPH_USER", "admin"),
                    "password": os.environ["TUGRAPH_PASSWORD"],
                },
            )
            r.raise_for_status()
            self.token = r.json()["jwt"]

    def run(self, q):
        # Only compiled internal templates can reach the REST endpoint.
        if not q.startswith("MATCH ") or re.search(
            r"(?i)\b(create|delete|merge|set|drop|call|remove|load|detach|union)\b|;|//|/\*",
            q,
        ):
            raise ValueError("只允许只读查询")
        if not self.token:
            self.login()
        for attempt in range(2):
            r = self.client.post(
                "/cypher",
                json={"graph": "default", "script": q},
                headers={"Authorization": "Bearer " + self.token},
            )
            if r.status_code not in (401, 403) or attempt:
                break
            self.login()
        r.raise_for_status()
        body = r.json()
        keys = [h["name"] for h in body["header"]]
        return [dict(zip(keys, row)) for row in body["result"]]


graph = Graph()
