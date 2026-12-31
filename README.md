# 基于 GraphRAG 的诺贝尔奖得主科研合作与学术成果智能问答系统

**作业 4 · 得主图谱 / Laureate Atlas**　[实验报告与 12 张操作截图](docs/report.md) · [逐题评测](docs/evaluation.json) · [数据快照](docs/snapshot.json) · [快速复现](#快速复现)

**同获一项诺贝尔奖，能否据此认定两位科学家共同发表过论文？**

1962 年，沃森、克里克和威尔金斯共同获得诺贝尔生理学或医学奖。把三人两两配对，只有一对在论文表中有合著记录。沃森与克里克共同署名了 6 篇论文，威尔金斯与沃森、威尔金斯与克里克这两对都没有查到共同署名记录。这个结果只能说明当前论文表的收录情况，不能排除他们曾有其他形式的合作。

把同样的问题扩展到全库，339 对共同获奖者中有 **142 对（41.9%）** 能查到共同署名记录，另外 197 对缺少这项证据。[查看统计方法与查询](#共同获奖与合著有多少重合)

本项目把「有共同署名记录」作为衡量科研合作的标准。查获奖信息时，系统从人物节点找到对应年度奖项的官方记录。查合作时，系统要求两人的署名指向同一个有效论文编号。读者可以从中文回答进入关系图，再沿着合作关系回查题名、年份、原始记录和可用的 DOI。

![知识问答实测。左侧是沃森和克里克的共同论文，右侧是两位科学家与六条题录组成的子图](docs/img/01-chat.png)

*图 1　左侧每个证据编号都对应右侧一篇论文。选择「Cypher」可查看该轮实际执行的查询。*

| 课程环节 | 本项目完成的工作 | 可直接核查的材料 |
|---|---|---|
| 领域数据资源 | 整理 93,394 条论文发表记录，补充官方获奖信息 | [来源与处理脚本](scripts/prepare.py) |
| 图谱构建与 TuGraph 存储 | 6 类实体、7 类关系，共 94,199 个节点和 185,214 条边 | [Schema](docs/schema.json) · [导入数量核对](docs/img/10-import.png) |
| 问题理解与图检索 | 识别人名与追问，生成只读 Cypher，检索论文、邻居与路径 | [查询实现](src/atlas.py) · [实际查询截图](docs/img/02-cypher.png) |
| GraphRAG 与证据溯源 | 将图查询结果组织成带编号的证据，生成回答并检查引用 | [追问结果](docs/img/03-follow.png) · [无匹配记录示例](docs/img/11-empty.png) |
| 前后端应用与评估 | 完成场景 C「对话式智能工作台」和场景 E「高可信知识问答」 | [前端](web/src) · [接口](src/main.py) · [测试结果](docs/evaluation.json) |

## 用三个问题读懂系统

以下结果来自本次数据快照。点击表中的链接即可在 GitHub 查看操作过程，无需先安装环境。

| 在系统中提问或操作 | 实测结果 | 可以据此判断什么 |
|---|---|---|
| [沃森和克里克共同发表过哪些论文？](docs/img/01-chat.png) | 6 条共同署名记录 | 两人都出现在同一论文 ID 下，有题录可查 |
| [其中哪些发表于他们获奖之前？](docs/img/03-follow.png) | 1953 年 3 条，1954 年和 1956 年各 1 条 | 系统沿用上轮两个人物，按首次获奖年 1962 年筛选，得到 5 条 |
| [沃森与克鲁格之间有怎样的合作路径？](docs/img/05-path.png) | 直接合著 0 条，最短路径为 2 跳 | 两人可经共同合作者建立联系，仍缺少直接合著证据 |

### 一条答案怎样追溯到原始数据

以图 1 的第 2 条证据为例，论文表第 67,995 条记录对应沃森，第 68,088 条对应克里克（表头计为第 1 条）。两个来源人物编号分别是 `30130` 和 `30131`，两条记录却有相同的论文编号 `2126466006`。因此图中只创建一个论文节点，连接两条署名边。点击 [DOI 10.1038/171737a0](https://doi.org/10.1038/171737a0) 可进一步核对这篇 1953 年的论文。

这也解释了为什么要按论文编号去重。两人还有两条题名相同的记录，分别发表于 [1953 年](https://doi.org/10.1038/171964b0) 和 [1993 年](https://doi.org/10.1001/jama.1993.03500150079031)。若只按标题合并，追问中就看不到获奖前后两次发表的区别。这里的 6 条指独立题录，不能据此推断研究发现的数量。

### 最短路径和共同合作者有什么区别

![图谱探索实测。沃森经克里克连接克鲁格，路径下方可逐段查看合著论文](docs/img/05-path.png)

*图 2　选中沃森与克鲁格，切换到「最短合作路径」。点击下方的「查看合著论文」可逐段核对。*

图中展示了一条最短路径。沃森与克里克有 6 条合著记录，克里克与克鲁格有 1 条，后者可追溯到 1958 年的 [Diffraction by helical structures](https://doi.org/10.1107/S0365110X58000517)。

如果把查询切换成「共同合作者」，还会找到另一位中间人 Sydney Brenner。**此处有 2 位共同合作者、4 条合作边，最短距离为 2 跳。** [评测文件](docs/evaluation.json)中该题的预期值为 4，因为接口返回的是两边各自连向共同合作者的关系条数。

## 从原始记录到知识图谱

### 如何确定人物和论文的身份

论文数据来自 [Harvard Dataverse 归档](https://doi.org/10.7910/DVN/6NJ5RN)的 [TidyTuesday 整理版](https://github.com/rfordatascience/tidytuesday/tree/main/data/2019/2019-05-14)。实际收录的获奖年份为 1902—2016 年，覆盖物理学、化学、生理学或医学三个奖项。另从 [Nobel Prize API](https://www.nobelprize.org/about/developer-zone-2/) 获取英文姓名、出生日期、获奖机构与授奖理由。

| 数据问题 | 处理方法 | 对结果的影响 |
|---|---|---|
| 两套来源的人物编号不同 | 先按奖项类别、年份缩小候选，再匹配规范化姓名。535 个来源编号得到唯一候选，另 10 个经复核指定映射 | 545 个来源编号对齐至 542 位科学家。桑格、巴丁等重复获奖者各保留一个人物节点和多次获奖关系 |
| 同一篇论文出现多次 | 论文按 `paper_id` 去重，署名按「官方人物编号、论文编号」去重 | 93,394 条记录扣除 33 条无编号记录、161 条重复署名，得到 93,200 条署名边，指向 89,942 个论文节点 |
| 发表年份与人物生平矛盾 | 用官方出生年交叉检查，保留原始数据以便复核 | 31 条记录早于署名者出生年，从人物检索与趋势中排除。另有 2 篇年份未知，趋势统计最终使用 89,909 篇 |
| 机构与获奖依据容易混淆 | 分别保存论文表机构、获奖时机构、数据集获奖相关标记和官方授奖理由 | 可以区分某篇论文的来源标记、获奖时的任职机构与官方说明 |

### 一个缺失值会怎样改变合作网络

原表用 `NA` 表示缺失值。33 条缺少论文编号的记录涉及 25 位得主。如果把 `NA` 当作有效编号，这 25 人就会被当成同一篇论文的作者，两两组合得到 25 × 24 ÷ 2 = 300 对关系。

我用同一份 CSV 做了两次统计，只改变缺失编号的处理方式。保留 `NA` 作为编号时得到 826 对合作者，按[数据处理脚本](scripts/prepare.py)排除缺失编号后得到 527 对。两者相差 299 对，因为其中 1 对本来就有其他合著记录，错误合并只会让这条边的权重多 1。

排除缺失编号后再检查这 299 对人物，**其中 296 对在图中没有任何路径，另外 3 对需要经过多跳才能相连。** 如果直接使用错误合并的图来回答「两人是怎样联系起来的」，系统会给出一跳直达的路径，却拿不出支持这一步的有效论文编号。

### 为什么同时保留署名边和合作边

```mermaid
flowchart LR
    A["科学家 A"] -->|AUTHORED| P["论文"]
    B["科学家 B"] -->|AUTHORED| P
    P -->|PUBLISHED_IN| J["期刊"]
    A -.->|COAUTHOR| B
    A -->|WON| W["年度奖项"]
    W -->|FIELD| D["学科"]
    A -->|AT_AWARD| I["机构"]
    A -->|RECORDED_AT| I
```

署名边保存原始记录编号，适合回答「哪篇论文支持这条关系」。合作边把同一对科学家共同署名的不同论文数存为权重，适合查询邻居、合作排名和路径。图中的虚线表示由署名记录推导出的关系。每对人物只存一条合作边，遍历时允许双向访问。路径查询从 TuGraph 读取当前 527 条合作边，在后端用广度优先搜索求最少跳数。合作次数不参与距离计算。因此，最短路径回答的是「最少经过几位中间人」，无法判断哪条路径上的合作最密切。

### 共同获奖与合著有多少重合

按获奖年份和奖项类别分组，将每组得主两两配对，得到 339 对共同获奖者。再按有效论文编号分组，将每篇论文的库内署名者两两配对，得到 527 对合作者。人物编号按固定顺序排列，每一对只计一次。用 TuGraph 查询后，再从论文 CSV 和人物映射表独立重算，两种方法得到相同的数量。

| 人物对 | 数量 | 解释 |
|---|---:|---|
| 共同获奖且有合著记录 | 142 | 占 339 对共同获奖者的 41.9% |
| 共同获奖，未查到合著记录 | 197 | 只凭同奖关系推断合作会产生 197 对缺少论文依据的关联 |
| 有合著记录，未共同获奖 | 385 | 只从共同获奖名单出发还会遗漏这些合作关系 |

上述比例描述这份数据的覆盖情况。论文库收录不完整，无法据此估计所有诺奖得主在现实中的合作比例。

<details>
<summary>展开复查两条 TuGraph 查询及计数方法</summary>

第一条查询返回 339 对共同获奖者。用 `a.uid < b.uid` 排除本人和反向重复，`DISTINCT` 消除重复人物对。

```cypher
MATCH (a:Scientist)-[:WON]->(p:Prize)<-[:WON]-(b:Scientist)
WHERE a.uid < b.uid
RETURN DISTINCT a.uid AS a, b.uid AS b
```

第二条查询加入合著关系后返回 142 对。用 339 减去 142 得到仅有共同获奖记录的 197 对。再用 [COAUTHOR 实查总数](docs/img/10-import.png) 527 减去 142，得到其余 385 对。

```cypher
MATCH (a:Scientist)-[:WON]->(p:Prize)<-[:WON]-(b:Scientist),
      (a)-[:COAUTHOR]-(b)
WHERE a.uid < b.uid
RETURN DISTINCT a.uid AS a, b.uid AS b
```

</details>

<details>
<summary>不启动数据库，直接用 Python 复核两组实验</summary>

完成[数据准备](#1-准备数据和前端)中的 `python scripts/prepare.py` 后，在仓库根目录执行以下代码。它沿用已生成的人物映射，直接读取原始论文表，不读取 TuGraph 的查询结果。因此它可以核对分组和计数逻辑，但无法独立验证姓名映射是否正确。

```python
import csv
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path

people = json.loads(Path('data/crosswalk.json').read_text(encoding='utf-8'))
prizes, papers = defaultdict(set), defaultdict(set)
with open('data/pubs.csv', encoding='latin1', newline='') as source:
    for row in csv.DictReader(source):
        person = people[row['laureate_id']]
        prizes[row['category'], row['prize_year']].add(person)
        papers[row['paper_id'].strip()].add(person)

def pairs(groups):
    return {pair for group in groups for pair in combinations(sorted(group), 2)}

shared = pairs(prizes.values())
with_missing = pairs(papers.values())
missing = papers.pop('NA')
coauthors = pairs(papers.values())
print(len(missing), len(with_missing), len(coauthors))  # 25 826 527
print(len(shared), len(shared & coauthors))              # 339 142
print(len(shared - coauthors), len(coauthors - shared))  # 197 385

# 用有效合著记录建无向图，检查错误新增的边会连接哪些人。
neighbors = defaultdict(set)
for a, b in coauthors:
    neighbors[a].add(b)
    neighbors[b].add(a)

def reachable(start):
    seen, todo = {start}, [start]
    while todo:
        for node in neighbors[todo.pop()] - seen:
            seen.add(node)
            todo.append(node)
    return seen

extra = with_missing - coauthors
print(len(extra), sum(b not in reachable(a) for a, b in extra))  # 299 296
```

</details>

## 从中文问题到可核验的回答

这里的 GraphRAG 将图检索与回答生成分开。以「其中哪些发表于他们获奖之前？」为例，系统需要沿用上轮的两位人物，找到双方共同署名的论文，再比较发表年与获奖年。仅凭题名中的关键词无法确认作者和时间关系。系统先在图中筛出符合条件的题录，再交给模型组织语言。这样，读者可以分别核查系统是否找对了论文，以及回答是否忠实于论文记录。

1. **恢复上下文。** 前端传入当前选中的对话，后端从会话中取得沃森与克里克的图谱编号 `s373` 和 `s372`。SQLite 保存会话，TuGraph 保存领域知识。
2. **生成只读查询（Text2Cypher）。** 启用模型时，DeepSeek V4.1 Flash 输出查询意图、时间条件、人名和追问标志。后端校验人物编号及参数，再把 `papers` 和 `before` 编译成固定的 Cypher 查询模式。两人首次获奖年份不同时，采用较早的一年作为「两人获奖前」的上界。
3. **检索并组织证据。** 两条署名边必须指向同一篇论文。系统排除未知年份和异常记录，保留总数，最多取 12 条题录供界面展示和模型引用。
4. **生成并核对回答。** 模型依据本轮证据生成中文摘要。后端检查引用编号是否越界，并核对回答中 1800—2099 年的年份是否出现在本轮输入材料中。若生成超时或校验失败，页面仍能显示查询摘要。无匹配记录时直接提示证据不足。

下面是本次追问所执行查询的精简版，仅保留年份与 DOI 两列。完整查询还会返回题名、期刊、原始记录号和获奖相关标记。

```cypher
MATCH (a:Scientist {uid:'s373'})-[:AUTHORED]->(p:Paper)<-[:AUTHORED]-(b:Scientist {uid:'s372'})
WHERE p.yr > 0 AND p.yr < 1962
RETURN p.yr AS yr, p.doi AS doi ORDER BY yr
```

![多轮问答实测。沿用两位人物，加上首次获奖年份的限制后，保留五篇论文](docs/img/03-follow.png)

*图 3　场景 C 通过追问复用人物信息，场景 E 通过可点击的题录和实际查询支持复核。*

## 应用演示与实验评估

| 演示入口 | 操作 | 观察结果 |
|---|---|---|
| [知识问答](docs/img/04-partners.png) | 继续追问「他们还与哪些诺贝尔奖得主合作过？」 | 排除两人彼此的合作边，返回 14 条关系，展示其中 12 条 |
| [图谱探索](docs/img/12-compare.png) | 仅选沃森，切换到「获奖前后比较」 | 获奖前 20 篇，当年 3 篇，获奖后 67 篇。区间长短不同，页面同时给出年均值 |
| [科研分析](docs/img/06-ranking.png) | 选择「仅看跨学科」，点开排名第一的人物对 | 115 对合作双方的获奖学科不同。Corey 与 Samuelsson 有 [15 条合著记录](docs/img/07-detail.png) |
| [数据与评估](docs/img/10-import.png) | 点击「实时核对」 | 逐类执行计数查询，6 类节点和 7 类关系的数量与导入清单全部一致 |
| [无证据问题](docs/img/11-empty.png) | 查询屠呦呦与爱因斯坦的合著论文 | 返回 0 条。保留两个人物节点，不创建合作连线 |

**检索测试通过 48 / 48 项，接口与保护测试通过 4 / 4 项。** [检索评测](scripts/evaluate.py)关闭模型调用，用原始数据和已有身份映射重算预期结果，部分问题使用指定预期值。每题核对查询类型和返回数量，部分题目还核对具体证据。下表列出测试覆盖范围。

| 测试组 | 通过数 | 检查重点 |
|---|---:|---|
| 单人物 | 24 / 24 | 8 位得主的论文、合作者和获奖信息 |
| 双人物及追问 | 16 / 16 | 4 组人物的合著、获奖前筛选、最短路径与共同合作者 |
| 综合及边界问题 | 8 / 8 | 排名、跨学科、年份、机构、获奖标记、前后比较、歧义与域外问题 |
| [接口与保护测试](tests/test_app.py) | 4 / 4 | 只读限制、会话隔离、搜索与路径、无效引用回退 |

**模型单独验证。** 原实验共发起 18 次模型请求，包含连通性检查、规划、回答和重试。首次生成曾超时，图 1 使用精简题录重试后的回答。双人追问也曾出现只概括一人的情况，因此系统优先给每人保留一条证据，并检查双人合作回答中的姓名。48 项检索测试没有测量模型回答准确率，引用编号正确也不能证明每个断言都正确。

**解释范围。** 图谱仅覆盖论文表中可对齐的三类奖项得主，缺少大量未获奖作者。共同合作者与路径只在这个范围内成立。姓名缩写、机构更名及个别作者归属仍需人工核实。获奖前后论文数的变化只能描述发表记录，不能据此推断获奖的因果影响。

## 快速复现

GitHub 提供报告、截图和代码。交互系统在本机运行，前端由 React、TypeScript、Tailwind CSS 和 AntV G6 实现，FastAPI 同时提供静态页面和查询接口。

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

首次准备会下载论文 CSV 和诺奖 API 数据，随后优先复用 `data/` 中的快照。生成的 `data/import/` 包含 13 张 CSV 表与一份导入清单。遇到无法唯一对齐的姓名时脚本会报告编号，避免静默建立错误关系。

### 2. 在独立容器中导入 TuGraph

```bash
docker run -d --name laureate-atlas -p 127.0.0.1:27070:7070 \
  -v laureate-atlas-db:/atlas --entrypoint /bin/bash \
  tugraph/tugraph-runtime-centos7:4.5.1 -c 'sleep infinity'
bash scripts/import.sh
```

导入脚本用于全新的卷，不带覆盖选项。若图数据库在远端 WSL，先将 scripts/import.sh 与 data/import/ 保持相同目录结构复制到该主机，在那里运行以上两条命令。Docker Desktop 可在已启用 WSL 集成的终端使用。若使用 Windows 客户端，在远端设置环境变量 `DOCKER_BIN` 指向 `docker.exe`。随后在本机另开终端运行以下命令，使用已有 SSH 别名与对应端口。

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

## 数据使用说明

数据来自 [Harvard Dataverse](https://doi.org/10.7910/DVN/6NJ5RN)、[TidyTuesday 整理版](https://github.com/rfordatascience/tidytuesday/tree/main/data/2019/2019-05-14) 和 [Nobel Prize API](https://www.nobelprize.org/about/developer-zone-2/)。遵循[诺奖数据服务使用条款](https://www.nobelprize.org/about/terms-of-use-for-api-nobelprize-org-and-data-nobelprize-org/)。本项目是独立课程实验，与数据提供方无隶属关系。
