"""Persist a reproducible, three-turn example. Set ATLAS_API_KEY for live generation."""

from src.main import Chat, chat, history
from src.store import usage

session = "showcase-papers"
questions = [
    "沃森和克里克合著了多少篇论文？请列举代表性成果。",
    "其中哪些发表于他们获奖之前？",
    "他们还与哪些诺贝尔奖得主合作过？",
]
if __name__ == "__main__":
    for q in questions:
        if any(t["question"] == q for t in history(session)):
            continue
        r = chat(Chat(question=q, session=session))
        print(
            usage(),
            r["kind"],
            r["period"],
            r["engine"],
            r["total"],
            r["answer"],
            flush=True,
        )
