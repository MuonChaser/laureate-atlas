"""Initialize credentials only for a freshly created, local project database."""

import getpass, secrets
from pathlib import Path
import httpx
from dotenv import dotenv_values


def main():
    file = Path(".env")
    if not file.exists():
        file.write_text(Path(".env.example").read_text())
    file.chmod(0o600)
    config = dotenv_values(file)
    if (
        config.get("TUGRAPH_PASSWORD")
        or config.get("TUGRAPH_URL") != "http://127.0.0.1:27070"
    ):
        raise SystemExit("仅用于本项目新建的本机端口与空密码配置。")
    old = getpass.getpass("新建容器的初始管理密码：")
    if any(char in old for char in "'\\\r\n"):
        raise SystemExit("请从图数据库控制台配置。")
    c = httpx.Client(base_url=config["TUGRAPH_URL"], trust_env=False, timeout=10)
    r = c.post("/login", json={"user": "admin", "password": old})
    r.raise_for_status()
    if not r.json().get("default_password"):
        raise SystemExit("已设置独立密码。")
    c.headers["Authorization"] = "Bearer " + r.json()["jwt"]
    new = secrets.token_hex(20)
    file.write_text(
        file.read_text().replace(
            "TUGRAPH_PASSWORD=\n", "TUGRAPH_PASSWORD=" + new + "\n"
        )
    )
    assert dotenv_values(file)["TUGRAPH_PASSWORD"] == new
    c.post(
        "/cypher",
        json={
            "graph": "default",
            "script": f"CALL dbms.security.changePassword('{old}','{new}')",
        },
    ).raise_for_status()
    print("已将独立数据库密码存入本机 .env。")


if __name__ == "__main__":
    main()
