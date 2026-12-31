import { useState, useEffect, useRef, Fragment } from "react";
import { createRoot } from "react-dom/client";
import {
  Atom,
  MessagesSquare,
  Network as Net,
  ChartNoAxesCombined,
  Database,
  ArrowUp,
  BookOpen,
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  Plus,
  Search,
  CodeXml,
  Check,
  RotateCw,
  GitFork,
  UserRound,
  ExternalLink,
  Clock3,
} from "lucide-react";
import { Network, type Datum, type Result, type Row } from "./network";
import "./style.css";

const pages = ["知识问答", "图谱探索", "科研分析", "数据与评估"];
const icons = [MessagesSquare, Net, ChartNoAxesCombined, Database];
const cats: Record<string, string> = {
  chemistry: "化学",
  physics: "物理学",
  medicine: "生理学或医学",
};
type Person = {
  name: string;
  id: string;
  cn: string;
  cat: string;
  years: number[];
  total: number;
};
type Stats = {
  nodes: Record<string, number>;
  edges: Record<string, number>;
  model: string;
  raw: number;
  ids: number;
  duplicates: number;
  manual: number;
  skipped: number;
  categories: Record<string, number>;
  trend: [number, number][];
  journals: [string, number][];
  evaluation?: { passed: number; total: number; checked: boolean };
};
const num = (n: number) => n.toLocaleString("en-US");
const sum = (obj: Record<string, number>) =>
  Object.values(obj).reduce((a, b) => a + b, 0);
const pad = (n: number) => String(n).padStart(2, "0");
const topics = [
  "沃森和克里克共同发表过哪些论文？",
  "杨振宁和李政道的合著论文",
  "屠呦呦获得了什么奖？",
  "哪些科学家之间存在跨学科合作？",
];
async function api<T>(url: string, body?: object): Promise<T> {
  const r = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!r.ok) throw Error((await r.json()).detail || "请求未完成");
  return r.json();
}
function Evidence({
  row,
  i,
  onPair,
}: {
  row: Row;
  i: number;
  onPair: (a: string, b: string) => void;
}) {
  return (
    <article className="evidence">
      <span className="index">{pad(i + 1)}</span>
      <div className="min-w-0 grow">
        <strong>{row.title}</strong>
        <p>
          {[row.yr, row.journal || row.authors, row.detail]
            .filter(Boolean)
            .join("  ·  ")}
        </p>
        {row.kind === "pair" ? (
          <button className="link" onClick={() => onPair(row.src!, row.dst!)}>
            查看合著论文 <ArrowUpRight />
          </button>
        ) : (
          <div className="flex gap-2 flex-wrap">
            {row.url && (
              <a href={row.url} target="_blank" rel="noreferrer">
                {row.doi || "官方获奖记录"} <ExternalLink />
              </a>
            )}
            {row.seq && (
              <span>
                CSV 记录 #{[row.seq, row.otherSeq].filter(Boolean).join(" / #")}
              </span>
            )}
            {(row.marked || row.otherMark) && (
              <span className="tag">数据集标注 · 获奖相关</span>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
function GraphPane({
  r,
  onPair,
  openPerson,
}: {
  r: Result;
  onPair: (a: string, b: string) => void;
  openPerson: (id: string) => void;
}) {
  const [selected, select] = useState<Datum>(),
    [code, showCode] = useState(false);
  useEffect(() => {
    select(undefined);
    showCode(false);
  }, [r]);
  const evidence = r.rows.findIndex((t) => t.uid === selected?.id);
  return (
    <div className="card graphcard">
      <div className="bar">
        <span>
          <Net />
          关联子图
        </span>
        <button
          className={code ? "active" : ""}
          onClick={() => showCode(!code)}
        >
          <CodeXml />
          Cypher
        </button>
      </div>
      {code ? (
        <div className="queries">
          {r.queries.length
            ? r.queries.map((q, i) => (
                <pre key={i}>
                  {q
                    .replaceAll(" RETURN ", "\nRETURN ")
                    .replaceAll(" WHERE ", "\nWHERE ")
                    .replaceAll(" ORDER BY ", "\nORDER BY ")}
                </pre>
              ))
            : "当前问题未执行图查询。"}
        </div>
      ) : (
        <Network r={r} choose={select} active={selected?.id} />
      )}
      <div className="legend">
        <span>
          <i />
          科学家
        </span>
        <span>
          <i className="mint" />
          {r.nodes.some((x) => x.type === "prizes")
            ? "奖项"
            : r.nodes.some((x) => x.type === "institutions")
              ? "机构"
              : r.nodes.some((x) => x.type === "paper")
                ? "论文"
                : "合作对象"}
        </span>
        <span className="ml-auto">
          {r.nodes.length} 个节点 · {r.edges.length} 条关系
        </span>
      </div>
      {selected ? (
        <div className="peek">
          <button className="float-right" onClick={() => select(undefined)}>
            收起
          </button>
          {evidence >= 0 ? (
            <Evidence row={r.rows[evidence]} i={evidence} onPair={onPair} />
          ) : (
            <>
              <strong>{selected.label}</strong>
              <p>{selected.detail}</p>
              <button className="link" onClick={() => openPerson(selected.id)}>
                展开人物网络 <ArrowUpRight />
              </button>
            </>
          )}
        </div>
      ) : (
        <div className="hint">点击节点查看详情，拖动或滚动可调整视图</div>
      )}
    </div>
  );
}
function Analysis({
  stats,
  pair,
}: {
  stats: Stats;
  pair: (a: string, b: string) => void;
}) {
  const [d, set] = useState<{ top: Result; cross: Result }>(),
    [cross, toggle] = useState(false),
    [error, fail] = useState("");
  useEffect(() => {
    api<{ top: Result; cross: Result }>("analytics")
      .then(set)
      .catch((e) => fail(e.message));
  }, []);
  const bins: Record<string, number> = {};
  for (const [y, n] of stats.trend) {
    const key = y < 1900 ? "早期" : String(Math.floor(y / 10) * 10);
    bins[key] = (bins[key] || 0) + n;
  }
  const years = Object.keys(bins).filter((y) => y !== "早期");
  return (
    <>
      <h1>科研分析</h1>
      <p className="sub">
        按论文编号去重，统计库内收录情况。点击合作条目可回查论文。
      </p>
      <div className="dual">
        <div className="stack">
          <section className="card p-6">
            <h2>论文发表趋势</h2>
            <p className="muted">1900 年起每十年分组，最后一组截至 2018 年</p>
            <div className="bars">
              {years.map((y, i) => (
                <div key={y} title={y + " 年代 · " + num(bins[y]) + " 篇"}>
                  <span
                    style={{
                      height:
                        (bins[y] / Math.max(...Object.values(bins))) * 90 + "%",
                    }}
                  />
                  <small>{i % 2 === 0 ? y : ""}</small>
                </div>
              ))}
            </div>
            <p className="muted">
              未绘入图中的早期记录 {bins["早期"]} 篇。年代异常与缺失见数据页。
            </p>
          </section>
          <section className="card p-6">
            <h2>科学家学科分布</h2>
            {Object.entries(stats.categories).map(([c, v]) => (
              <div className="cat" key={c}>
                <span>{cats[c]}</span>
                <progress value={v} max={stats.nodes.Scientist} />
                <b>{v} 人</b>
              </div>
            ))}
          </section>
        </div>
        <section className="card p-6">
          <div className="flex justify-between items-center">
            <h2>合著数量排名</h2>
            <button className="link" onClick={() => toggle(!cross)}>
              {cross ? "查看全部" : "仅看跨学科"} <GitFork />
            </button>
          </div>
          <p className="muted">
            {cross ? "不同获奖学科" : "全部学科"} · 按共同论文数量降序
          </p>
          {error ||
            d?.[cross ? "cross" : "top"].rows.slice(0, 9).map((r, i) => (
              <button
                className="rank"
                key={i}
                onClick={() => pair(r.src!, r.dst!)}
              >
                <span>{pad(i + 1)}</span>
                <div>{r.title}</div>
                <b>{r.detail?.split(" ")[0]} 篇</b>
                <ChevronRight />
              </button>
            ))}
        </section>
      </div>
    </>
  );
}
function Quality({ s }: { s: Stats }) {
  const [details, setDetails] = useState<
    { label: string; query: string; expected: number; actual: number }[]
  >([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  async function verify() {
    setLoading(true);
    setErr("");
    setDetails([]);
    try {
      setDetails(await api<typeof details>("verify"));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  return (
    <>
      <h1>数据与评估</h1>
      <p className="sub">
        数据快照覆盖 1902—2016
        年获奖的三个自然科学奖项，论文年份与获奖年份分开统计。
      </p>
      <div className="stats">
        {[
          [s.raw, "原始发表记录"],
          [sum(s.nodes), "实体节点"],
          [sum(s.edges), "图谱关系"],
          [s.nodes.Paper, "独立论文"],
        ].map(([n, t]) => (
          <section key={t}>
            <small>{t}</small>
            <b>{num(+n)}</b>
          </section>
        ))}
      </div>
      <section className="card p-5 mb-5">
        <div className="flex justify-between items-center flex-wrap gap-3">
          <div>
            <h2>TuGraph 导入核对</h2>
            <small>按标签执行 13 条只读 Cypher，逐项比对导入清单。</small>
          </div>
          <button className="btn" onClick={verify} disabled={loading}>
            <RotateCw className={loading ? "animate-spin" : ""} />
            {loading ? "正在核对" : "实时核对"}
          </button>
        </div>
        {err && <p>{err}</p>}
        {details.length > 0 && (
          <div className="verify">
            <table>
              <thead>
                <tr>
                  <th>标签</th>
                  <th>Cypher</th>
                  <th>导入清单</th>
                  <th>实时查询</th>
                  <th>结果</th>
                </tr>
              </thead>
              <tbody>
                {details.map((x) => (
                  <tr key={x.label}>
                    <td>{x.label}</td>
                    <td>
                      <code>{x.query}</code>
                    </td>
                    <td>{num(x.expected)}</td>
                    <td>{num(x.actual)}</td>
                    <td>{x.expected === x.actual ? "一致" : "差异"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <div className="dual">
        <div className="stack">
          {[s.nodes, s.edges].map((obj, i) => (
            <section className="card p-5" key={i}>
              <h2>{i ? "关系类型" : "实体类型"}</h2>
              <div className="labels">
                {Object.entries(obj).map(([k, v]) => (
                  <span key={k}>
                    {k}
                    <b>{num(v)}</b>
                  </span>
                ))}
              </div>
            </section>
          ))}
        </div>
        <div className="stack">
          <section className="card p-6">
            <h2>数据质量</h2>
            <p>
              {s.ids} 个来源编号中，{s.manual}{" "}
              个经姓名与获奖信息人工复核，合并后得到 {s.nodes.Scientist}{" "}
              位科学家。{s.skipped} 条记录缺少论文编号，未计入合作网络。合并{" "}
              {s.duplicates} 条重复署名。
            </p>
            <p>
              4 个论文编号存在题名差异，保留首个非空题名。1
              个发表年份冲突，按未知处理。31
              条记录早于署名者出生年，保留原值供核查，从人物检索与发表趋势中排除。
            </p>
            <h2>检索验证</h2>
            <p>
              {s.evaluation
                ? "独立对照测试通过 " +
                  s.evaluation.passed +
                  " / " +
                  s.evaluation.total +
                  " 项。" +
                  (s.evaluation.checked
                    ? "节点和关系数量与导入清单一致。"
                    : "图谱数量待复核。")
                : "等待运行检索测试。"}{" "}
              检索结果与大模型生成质量分开评估。
            </p>
          </section>
          <section className="card p-6">
            <h2>数据来源</h2>
            {[
              [
                "Harvard Dataverse · 原始数据",
                "https://doi.org/10.7910/DVN/6NJ5RN",
              ],
              [
                "TidyTuesday · 论文发表记录",
                "https://github.com/rfordatascience/tidytuesday/tree/main/data/2019/2019-05-14",
              ],
              [
                "Nobel Prize · 获奖信息",
                "https://www.nobelprize.org/about/developer-zone-2/",
              ],
            ].map(([name, url]) => (
              <a
                key={name}
                className="source"
                href={url}
                target="_blank"
                rel="noreferrer"
              >
                {name}
                <ArrowUpRight />
              </a>
            ))}
          </section>
        </div>
      </div>
    </>
  );
}
function App() {
  const [page, nav] = useState(0),
    [stats, setStats] = useState<Stats>(),
    [people, setPeople] = useState<Person[]>([]),
    [history, setHistory] = useState<Result[]>([]),
    [idx, index] = useState(0);
  const [session, setSession] = useState(
      () => localStorage.getItem("atlas-session") || crypto.randomUUID(),
    ),
    [q, ask] = useState(""),
    [busy, wait] = useState(false),
    [err, fail] = useState(""),
    [ai, useAi] = useState(true),
    [open, expand] = useState(false);
  const [graph, setGraph] = useState<Result>(),
    [ids, setIds] = useState(["s373"]),
    [kind, setKind] = useState("partners"),
    [term, filter] = useState(""),
    [period, when] = useState("all");
  const [dropdown, drop] = useState(false);
  const chatRef = useRef<HTMLTextAreaElement>(null);
  const current = history[idx];
  const person = (id: string) => people.find((p) => p.id === id);
  function describe(id: string) {
    const p = person(id);
    return p?.cn || p?.name || id;
  }
  function reset() {
    const id = crypto.randomUUID();
    localStorage.setItem("atlas-session", id);
    setSession(id);
    setHistory([]);
    index(0);
    fail("");
    ask("");
    expand(false);
    drop(false);
  }
  useEffect(() => {
    const saved = localStorage.getItem("atlas-session");
    Promise.all([
      api<Stats>("stats"),
      api<Person[]>("search"),
      api<Result[]>("chat/" + (saved || "showcase-papers")),
    ])
      .then(([s, p, h]) => {
        setStats(s);
        setPeople(p);
        if (h.length) {
          setHistory(h);
          index(saved ? h.length - 1 : 0);
        } else if (!saved)
          api<Result>("graph?kind=papers&ids=s373,s372")
            .then((r) => setHistory([{ ...r, question: topics[0] }]))
            .catch((e) => fail(e.message));
      })
      .catch((e) => fail(e.message));
  }, []);
  async function send(text = q) {
    if (!text.trim() || busy) return;
    wait(true);
    fail("");
    drop(false);
    ask("");
    expand(false);
    try {
      const r = await api<Result>("chat", {
        session,
        question: text.trim(),
        model: ai,
        context: current ? { ids: current.ids, kind: current.kind } : undefined,
      });
      const h = [
        ...(localStorage.getItem("atlas-session") ? history : []),
        r,
      ].slice(-25);
      localStorage.setItem("atlas-session", session);
      setHistory(h);
      index(h.length - 1);
    } catch (e) {
      fail((e as Error).message);
      ask(text);
    } finally {
      wait(false);
    }
  }
  function explore(d: string[], k: string, p = "all") {
    setIds(d);
    setKind(k);
    when(p);
    nav(1);
    filter("");
    fail("");
    setGraph(undefined);
  }
  useEffect(() => {
    if (page !== 1) return;
    let ok = true;
    api<Result>(
      "graph?kind=" + kind + "&ids=" + ids.join(",") + "&period=" + period,
    )
      .then((r) => {
        if (ok) setGraph(r);
      })
      .catch((e) => {
        if (ok) fail(e.message);
      });
    return () => {
      ok = false;
    };
  }, [page, kind, ids, period]);
  const pair = (a: string, b: string) => explore([a, b], "papers");
  const show = (id: string) => explore([id], "partners");
  const pane = (r: Result) => (
    <GraphPane
      key={r.kind + JSON.stringify(r.ids) + r.period + r.question}
      r={r}
      onPair={pair}
      openPerson={show}
    />
  );
  function cite(text: string) {
    return text
      .replace(/\[(\d+)-(\d+)\]/g, (m, a, b) =>
        +b <= 12 && +b >= +a
          ? Array.from(
              { length: +b - +a + 1 },
              (_, i) => "[" + (+a + i) + "]",
            ).join("")
          : m,
      )
      .split(/(\[\d+\])/g)
      .map((v, i) =>
        /^\[\d+\]$/.test(v) ? (
          <button
            className="cite"
            key={i}
            onClick={() => {
              expand(true);
              requestAnimationFrame(() =>
                document
                  .getElementById("ref" + (+v.slice(1, -1) - 1))
                  ?.scrollIntoView({ behavior: "smooth", block: "center" }),
              );
            }}
          >
            {v.slice(1, -1)}
          </button>
        ) : (
          <Fragment key={i}>{v}</Fragment>
        ),
      );
  }
  return (
    <>
      <header>
        <div className="wrap head">
          <div className="brand">
            <span className="logo">
              <Atom />
            </span>
            <div>
              得主图谱<small>LAUREATE ATLAS</small>
            </div>
          </div>
          <nav>
            {pages.map((t, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={i}
                  className={page === i ? "on" : ""}
                  onClick={() => {
                    nav(i);
                    fail("");
                  }}
                >
                  <Icon />
                  {t}
                </button>
              );
            })}
          </nav>
          <div className="status">
            <i />
            TuGraph 4.5.1
          </div>
        </div>
      </header>
      <main className="wrap">
        {err && (
          <div className="error">
            {err}
            <button onClick={() => location.reload()}>
              <RotateCw />
              刷新
            </button>
          </div>
        )}
        {page === 0 && (
          <>
            <div className="title">
              <div>
                <h1>知识问答</h1>
                <p className="sub">
                  从科学家的合作关系出发，追溯每一篇论文与获奖记录。
                </p>
              </div>
              <div className="row">
                <button
                  className="btn"
                  disabled={busy}
                  onClick={() => drop(!dropdown)}
                >
                  <Clock3 />
                  对话记录
                </button>
                <button disabled={busy} className="solid" onClick={reset}>
                  <Plus />
                  新对话
                </button>
                {dropdown && (
                  <section className="card dropdown">
                    {history.length
                      ? history.map((x, i) => (
                          <button
                            key={i}
                            onClick={() => {
                              index(i);
                              drop(false);
                              expand(false);
                            }}
                          >
                            {x.question}
                          </button>
                        ))
                      : "暂无记录"}
                  </section>
                )}
              </div>
            </div>
            <div className="dual chat">
              <section className="card conversation">
                <div className="bar">
                  <span>
                    <MessagesSquare />
                    {localStorage.getItem("atlas-session")
                      ? "当前对话"
                      : "示例对话"}
                  </span>
                  <button title="切换模型或规则解析" onClick={() => useAi(!ai)}>
                    {ai ? "DeepSeek V4.1 Flash" : "仅图谱规则"}
                    <ChevronDown />
                  </button>
                </div>
                <div className="scroll" key={idx + "-" + history.length}>
                  {busy ? (
                    <div className="center">
                      <Atom className="animate-spin" />
                      正在检索图谱与核对证据…
                    </div>
                  ) : current ? (
                    <>
                      <div className="bubble">{current.question}</div>
                      <div className="assistant">
                        <div className="flex items-center gap-2">
                          <span className="mark">
                            <Atom />
                          </span>
                          <b>图谱助手</b>
                          <small>{current.engine}</small>
                        </div>
                        <div className="answer">{cite(current.answer)}</div>
                      </div>
                      {current.rows.length > 0 && (
                        <>
                          <div className="refs">
                            <span>
                              <BookOpen />
                              检索证据 <em>{current.total}</em>
                            </span>
                            <button onClick={() => expand(!open)}>
                              {open ? "收起" : "展开列表"}
                              <ChevronDown />
                            </button>
                          </div>
                          {current.rows
                            .slice(0, open ? 12 : 2)
                            .map((row, i) => (
                              <div key={i} id={"ref" + i}>
                                <Evidence row={row} i={i} onPair={pair} />
                              </div>
                            ))}
                          {current.total > current.rows.length && (
                            <small>已显示前 {current.rows.length} 项</small>
                          )}
                        </>
                      )}
                    </>
                  ) : (
                    <div className="intro">
                      <Atom />
                      <h2>探索诺奖得主的科研网络</h2>
                      {topics.map((t) => (
                        <button key={t} onClick={() => send(t)}>
                          {t}
                          <ArrowUpRight />
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <div className="composer">
                  <div className="suggest">
                    {(current?.ids.length === 2
                      ? ["其中哪些发表于他们获奖之前？", "他们还与谁合作过？"]
                      : ["沃森与克里克的合著论文", "跨学科合作有哪些？"]
                    ).map((t) => (
                      <button disabled={busy} onClick={() => send(t)} key={t}>
                        {t}
                      </button>
                    ))}
                  </div>
                  <div className="input">
                    <textarea
                      ref={chatRef}
                      placeholder="提问或继续追问…"
                      aria-label="问题"
                      maxLength={350}
                      rows={2}
                      value={q}
                      onChange={(e) => ask(e.target.value)}
                      onKeyDown={(e) => {
                        if (
                          e.key === "Enter" &&
                          !e.shiftKey &&
                          !e.nativeEvent.isComposing
                        ) {
                          e.preventDefault();
                          send();
                        }
                      }}
                    />
                    <button
                      aria-label="发送"
                      disabled={busy || !q.trim()}
                      onClick={() => send()}
                    >
                      <ArrowUp />
                    </button>
                  </div>
                </div>
              </section>
              {current ? (
                pane(current)
              ) : (
                <div className="card center">
                  <Net />
                  提问后在此查看关联子图
                </div>
              )}
            </div>
          </>
        )}
        {page === 1 && (
          <>
            <h1>图谱探索</h1>
            <p className="sub">
              选择一位科学家展开网络，或加入第二位科学家查找合作路径。
            </p>
            <div className="explore">
              <aside className="card p-5">
                <h2>选择科学家</h2>
                <div className="field">
                  <Search />
                  <input
                    placeholder="搜索中英文姓名"
                    value={term}
                    onChange={(e) => filter(e.target.value)}
                  />
                </div>
                <div className="people">
                  {people
                    .filter((p) =>
                      (p.cn + p.name)
                        .toLowerCase()
                        .includes(term.toLowerCase()),
                    )
                    .sort(
                      (a, b) =>
                        +ids.includes(b.id) - +ids.includes(a.id) ||
                        +!!b.cn - +!!a.cn,
                    )
                    .slice(0, 30)
                    .map((p) => (
                      <button
                        key={p.id}
                        onClick={() => {
                          const n = ids.includes(p.id)
                            ? ids.filter((v) => v !== p.id)
                            : [...ids.slice(-1), p.id];
                          if (n.length)
                            explore(n, n.length === 2 ? "papers" : "partners");
                        }}
                      >
                        <UserRound />
                        <div>
                          {p.cn || p.name}
                          <small>
                            {cats[p.cat]} · {p.years.join(" / ")}
                          </small>
                        </div>
                        {ids.includes(p.id) ? <Check /> : <Plus />}
                      </button>
                    ))}
                </div>
                <h2>查询关系</h2>
                <select
                  value={kind}
                  onChange={(e) => explore(ids, e.target.value)}
                >
                  {Object.entries({
                    partners: "合作网络",
                    papers: ids.length === 2 ? "合著论文" : "发表论文",
                    prizes: "获奖信息",
                    institutions: "获奖时机构",
                    compare: "获奖前后比较",
                    ...(ids.length === 2
                      ? { path: "最短合作路径", intersect: "共同合作者" }
                      : {}),
                  }).map(([v, l]) => (
                    <option key={v} value={v}>
                      {l}
                    </option>
                  ))}
                </select>
                {kind === "papers" && (
                  <select
                    value={period}
                    onChange={(e) => explore(ids, kind, e.target.value)}
                  >
                    {Object.entries({
                      all: "全部年份",
                      before: "获奖前",
                      after: "获奖后",
                      during: "首次获奖当年",
                      marked: "获奖相关标记",
                    }).map(([v, l]) => (
                      <option key={v} value={v}>
                        {l}
                      </option>
                    ))}
                  </select>
                )}
              </aside>
              <div className="stack">
                {graph ? (
                  <>
                    {pane(graph)}
                    <section className="card p-5">
                      <h2>{ids.map(describe).join(" × ")}</h2>
                      <p>{graph.answer}</p>
                      {graph.rows.map((r, i) => (
                        <Evidence row={r} i={i} key={i} onPair={pair} />
                      ))}
                    </section>
                  </>
                ) : (
                  <div className="center card">正在查询…</div>
                )}
              </div>
            </div>
          </>
        )}
        {page === 2 && stats && <Analysis stats={stats} pair={pair} />}
        {page === 3 && stats && <Quality s={stats} />}
        <footer>
          <span>
            <Database />
            {stats && num(stats.nodes.Scientist)} 位科学家　·　
            {stats && num(stats.nodes.Paper)} 篇论文
          </span>
          <span>数据来源　Harvard Dataverse　/　Nobel Prize API</span>
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
