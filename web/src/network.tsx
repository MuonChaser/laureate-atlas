import { useEffect, useRef, useState } from "react";
import { Graph, NodeEvent } from "@antv/g6";
import { Minus, Plus, Scan, Waypoints } from "lucide-react";

export type Datum = {
  id: string;
  label: string;
  type: string;
  detail?: string;
  yr?: number;
  doi?: string;
  uid?: string;
  years?: number[];
};
export type Edge = { source: string; target: string; label: string };
export type Row = {
  title: string;
  uid?: string;
  yr?: number;
  detail?: string;
  kind: string;
  doi?: string;
  journal?: string;
  authors: string;
  seq?: string;
  otherSeq?: string;
  src?: string;
  dst?: string;
  url?: string;
  marked?: string;
  otherMark?: string;
};
export type Result = {
  nodes: Datum[];
  edges: Edge[];
  rows: Row[];
  queries: string[];
  answer: string;
  kind: string;
  question?: string;
  total: number;
  engine: string;
  ids: string[];
  period: string;
};
const short = (s: string, n = 17) =>
  s.length > n ? s.slice(0, n - 1).trim() + "…" : s;
const colors = ["#126e68", "#203d5b", "#965f39", "#536797"];
export function Network({
  r,
  choose,
  active,
}: {
  r: Result;
  choose: (d: Datum) => void;
  active?: string;
}) {
  const box = useRef<HTMLDivElement>(null),
    ref = useRef<Graph | null>(null),
    click = useRef(choose);
  click.current = choose;
  const [problem, setProblem] = useState("");
  useEffect(() => {
    const root = box.current!;
    if (!r.nodes.length) return;
    let g: Graph | undefined, timer: number;
    function draw() {
      if (g && !g.destroyed) g.destroy();
      const w = root.clientWidth,
        h = root.clientHeight;
      if (!w || !h) return;
      const cx = w / 2,
        cy = h / 2;
      const both = r.nodes.filter((n) => n.type !== "scientist"),
        people = r.nodes.filter((n) => n.type === "scientist");
      const inner = r.ids.length ? r.ids : people.slice(0, 1).map((p) => p.id);
      const satellites = r.nodes.filter((n) => !inner.includes(n.id));
      const many = satellites.length > 12;
      const pos = r.nodes.map((n) => {
        const idx = inner.indexOf(n.id),
          j = satellites.indexOf(n);
        const person = n.type === "scientist",
          paper = n.type === "paper",
          focus = idx !== -1;
        const ang =
          (2 * Math.PI * j) / Math.max(satellites.length, 1) +
          (satellites.length % 2 ? -Math.PI / 2 : 0);
        const x = focus
          ? cx + (idx - (inner.length - 1) / 2) * Math.min(138, w * 0.28)
          : cx + Math.cos(ang) * (w * 0.5 - (many ? 63 : 82));
        const y = focus ? cy - 8 : cy - 9 + Math.sin(ang) * (h * 0.5 - 57);
        const c = focus
          ? colors[idx % 4]
          : person
            ? "#395c80"
            : paper
              ? "#16857b"
              : "#a06b38";
        const number = r.rows.findIndex((a) => a.uid === n.id) + 1;
        const label = paper
          ? (n.yr || "—") + "  ·  " + short(n.detail || "论文", 13)
          : short(n.label, many ? 11 : 18);
        const size = focus ? 58 : person ? (many ? 22 : 33) : 32;
        return {
          id: n.id,
          style: {
            x,
            y,
            size,
            fill: person ? c : paper ? "#ebf8f3" : "#fcf2df",
            stroke: person ? "white" : c,
            lineWidth: person ? 2 : 1.3,
            halo: focus,
            haloStroke: c,
            haloLineWidth: 10,
            haloStrokeOpacity: 0.1,
            badge: false,
            icon: true,
            iconText: person
              ? n.label.match(/[\u4e00-\u9fff]/)
                ? n.label.slice(0, 1)
                : n.label
                    .split(" ")
                    .map((t) => t[0])
                    .slice(0, 2)
                    .join("")
              : paper
                ? String(number).padStart(2, "0")
                : "◆",
            iconFill: person ? "white" : c,
            iconFontSize: focus ? 20 : 11,
            iconFontWeight: 600,
            labelText: label,
            labelPlacement: "bottom" as const,
            labelFill: "#263f51",
            labelFontSize: focus ? 14 : 11,
            labelFontWeight: focus ? 650 : 450,
            labelOffsetY: 6,
            labelBackground: true,
            labelBackgroundFill: "#f8faf9",
            labelBackgroundRadius: 4,
            labelPadding: [1, 3] as [number, number],
            cursor: "pointer" as const,
          },
        };
      });
      const edges = r.edges.map((e, i) => ({
        id: "edge" + i,
        source: e.source,
        target: e.target,
        style: {
          stroke: colors[Math.max(inner.indexOf(e.source), 0) % 4],
          lineWidth: 1.4,
          opacity: 0.46,
          lineDash: both.length ? undefined : [5, 3],
        },
      }));
      const container = document.createElement("div");
      root.replaceChildren(container);
      g = new Graph({
        container,
        width: w,
        height: h,
        data: { nodes: pos, edges },
        node: {
          type: "circle",
          state: { selected: { stroke: "#e39843", lineWidth: 4 } },
        },
        edge: { type: "quadratic", style: { curveOffset: 9 } },
        behaviors: ["drag-canvas", "zoom-canvas", "drag-element"],
        animation: false,
      });
      ref.current = g;
      g.on(NodeEvent.CLICK, (ev) => {
        const n = r.nodes.find(
          (d) => d.id === (ev as { target: { id: string } }).target.id,
        );
        if (n) click.current(n);
      });
      g.render().catch((err) => {
        console.error(err);
        if (g && !g.destroyed) setProblem("图形加载失败，请刷新页面");
      });
    }
    let size = "";
    const obs = new ResizeObserver(() => {
      const next = root.clientWidth + "x" + root.clientHeight;
      if (next === size) return;
      size = next;
      window.clearTimeout(timer);
      timer = window.setTimeout(draw, 80);
    });
    obs.observe(root);
    return () => {
      obs.disconnect();
      clearTimeout(timer);
      if (g && !g.destroyed) g.destroy();
      ref.current = null;
    };
  }, [r]);
  useEffect(() => {
    const g = ref.current;
    if (g && g.rendered)
      g.setElementState(
        Object.fromEntries(
          r.nodes.map((n) => [n.id, n.id === active ? ["selected"] : []]),
        ),
      );
  }, [active, r]);
  return (
    <div className="network">
      <div ref={box} className="canvas" />
      {(!r.nodes.length || problem) && (
        <div className="center">
          <Waypoints />
          {problem || "没有关联子图"}
        </div>
      )}
      <div className="tools">
        <button title="放大" onClick={() => ref.current?.zoomBy(1.2)}>
          <Plus />
        </button>
        <button title="缩小" onClick={() => ref.current?.zoomBy(0.8)}>
          <Minus />
        </button>
        <button title="适应画布" onClick={() => ref.current?.fitView()}>
          <Scan />
        </button>
      </div>
    </div>
  );
}
