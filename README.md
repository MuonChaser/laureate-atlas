# 基于 GraphRAG 的诺贝尔奖得主科研合作与学术成果智能问答系统

**作业 4 · 得主图谱 / Laureate Atlas**　[实验报告与操作截图](docs/report.md) · [48 项检索评测](docs/evaluation.json) · [图谱 Schema](docs/schema.json) · [数据统计与来源](docs/snapshot.json)

沃森和克里克共同发表了哪些论文？其中哪些早于他们获奖的年份？系统先在 TuGraph 找出两人共同署名的论文，再依据首次获奖年份筛选。当前数据快照返回 6 条合著记录，其中 5 条早于 1962 年。点击证据编号可以核对题名、发表年份、原始记录和 DOI。

![合著查询与证据子图](docs/img/01-chat.png)

本项目使用 TuGraph 4.5.1 存储 94,199 个节点与 185,214 条关系。FastAPI 负责受约束的 Text2Cypher、检索和证据组织，SQLite 保存本地会话与调用计数。React、TypeScript、Tailwind CSS 与 AntV G6 实现问答、图谱探索、科研分析和数据核对。应用默认仅在本机提供服务。GitHub 展示报告与源码。

## 快速复现

以下命令在仓库根目录运行。测试环境使用 Python 3.12、Node.js 26、npm 和 Linux x86_64 Docker。另需 curl 与 tar。源码不包含原始数据、数据库文件或密钥。

### 1. 准备数据和前端

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/prepare.py
npm --prefix web ci
npm --prefix web run build
```

首次准备会下载论文 CSV 和诺奖 API 数据，随后优先复用 data/ 中的快照。生成的 data/import/ 包含 13 张 CSV 表与一份导入清单。遇到无法唯一对齐的姓名时脚本会报告编号，避免静默建立错误关系。

### 2. 在独立容器中导入 TuGraph

```bash
docker run -d --name laureate-atlas -p 127.0.0.1:27070:7070 \
  -v laureate-atlas-db:/atlas --entrypoint /bin/bash \
  tugraph/tugraph-runtime-centos7:4.5.1 -c 'sleep infinity'
bash scripts/import.sh
```

导入脚本用于全新的卷，不带覆盖选项。若图数据库在远端 WSL，先将 scripts/import.sh 与 data/import/ 保持相同目录结构复制到该主机，在那里运行以上两条命令。Docker Desktop 可在已启用 WSL 集成的终端使用；若使用 Windows 客户端，在远端设置环境变量 DOCKER_BIN 指向 docker.exe。随后在本机另开终端运行以下命令，使用已有 SSH 别名与对应端口。

```bash
bash scripts/tunnel.sh YOUR_SSH_HOST 22
```

所有配置均指向本机回环端口。首次启动新实例后运行 `python scripts/secure.py`，在隐藏输入中填写该镜像文档规定的初始管理员密码，脚本将其换成随机密码并写入权限为 600 的 .env。已有独立实例请直接参照 [.env.example](.env.example) 配置连接。

容器停止后数据卷仍然保留。重启现有容器只需执行以下命令，无需重新导入。

```bash
docker start laureate-atlas
docker exec -d laureate-atlas lgraph_server -c /usr/local/etc/lgraph.json --directory /atlas/db -d run
```

### 3. 运行与验收

如需生成式问答，在本机 .env 中配置 ATLAS_API_KEY。项目仅将问题、相关姓名和公开的检索结果发送到 15token 的 deepseek-v4.1-flash。没有密钥也可以运行规则检索、图查询与评测。模型请求上限为每个本地会话数据库共 20 次，超时计入额度，达到上限自动使用规则路径。

```bash
python -m scripts.evaluate
python -m pytest -q
python -m scripts.demo
python -m uvicorn src.main:app --host 127.0.0.1 --port 8787
```

打开 [本地应用](http://127.0.0.1:8787)。示例脚本会将三轮问答写入本机的示例会话，已保存的问题不会重复调用。可在「对话记录」切换示例，或在「新对话」中提问。图谱探索支持英文姓名检索全部入库科学家，常用中文别名见数据脚本。首次运行生成的展示内容可能因模型输出而异。

在另一个已激活虚拟环境的终端运行 `python -m playwright install chromium` 和 `python scripts/screens.py`，可重新截取 12 张操作图。交互式接口说明见 [FastAPI 文档](http://127.0.0.1:8787/docs)。

| 接口 | 功能 |
|---|---|
| POST /api/chat | 传入 session、question 和可选的 model、context，返回回答、证据、只读查询与子图 |
| GET /api/chat/{session} | 读取最近 25 轮本地记录 |
| GET /api/search?q=Watson | 在已对齐的人名及别名中搜索 |
| GET /api/graph?kind=papers&ids=s373,s372&period=before | 直接检索双人获奖前合著记录 |
| GET /api/analytics | 全部合作与跨学科合作排名 |
| GET /api/stats、GET /api/verify | 快照统计与 13 类标签的实时查库核对 |

## 资料与边界

数据来自 [Harvard Dataverse](https://doi.org/10.7910/DVN/6NJ5RN)、[TidyTuesday 整理版](https://github.com/rfordatascience/tidytuesday/tree/main/data/2019/2019-05-14) 和 [Nobel Prize API](https://www.nobelprize.org/about/developer-zone-2/)。遵循[诺奖数据服务使用条款](https://www.nobelprize.org/about/terms-of-use-for-api-nobelprize-org-and-data-nobelprize-org/)。本项目是独立课程实验，与数据提供方无隶属关系。

图中只包含能够从选定论文数据集对齐的三类奖项得主。合著关系以同一论文 ID 的署名记录为依据，数据集中的获奖相关标记不能取代官方授奖理由。详见[方法、评测和局限](docs/report.md)。
