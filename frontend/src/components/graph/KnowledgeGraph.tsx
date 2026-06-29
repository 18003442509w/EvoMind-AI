import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";
import { Loader2, RotateCcw } from "lucide-react";

interface GraphNode {
  id: string;
  label: string;
  type: "note" | "concept";
  difficulty?: number;
  digestLevel?: number;
}

interface GraphLink {
  source: string;
  target: string;
  type: string;
}

interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

const API = "http://localhost:8002";

const COLOR_MAP: Record<string, string> = {
  note: "#58a6ff",
  concept: "#f78166",
};

export default function KnowledgeGraph() {
  const svgRef = useRef<SVGSVGElement>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], links: [] });
  const [stats, setStats] = useState({ conceptCount: 0, noteCount: 0, linkCount: 0 });

  useEffect(() => {
    fetch(`${API}/api/dashboard/graph`)
      .then((r) => r.json())
      .then((data: GraphData) => {
        if (!data.nodes || data.nodes.length === 0) {
          setError("暂无知识图谱数据。请先在「知识摄入」页面添加内容，系统会自动提取概念并构建关联。");
          return;
        }
        setGraphData(data);
        setStats({
          conceptCount: data.nodes.filter((n) => n.type === "concept").length,
          noteCount: data.nodes.filter((n) => n.type === "note").length,
          linkCount: data.links.length,
        });
      })
      .catch(() => {
        setError("无法连接到后端服务，请确认服务是否已启动。");
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!svgRef.current || loading || graphData.nodes.length === 0) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const width = svgRef.current.clientWidth || 800;
    const height = svgRef.current.clientHeight || 550;

    // 过滤孤立连线（source/target 在节点中存在）
    const nodeIds = new Set(graphData.nodes.map((n) => n.id));
    const validLinks = graphData.links.filter(
      (l) => nodeIds.has(l.source as string) && nodeIds.has(l.target as string)
    );

    // 深拷贝节点数据给 d3 simulation（d3 会修改节点对象）
    const simNodes: any[] = graphData.nodes.map((n) => ({
      ...n,
      x: undefined,
      y: undefined,
    }));

    const simLinks: any[] = validLinks.map((l) => ({
      source: l.source,
      target: l.target,
      type: l.type,
    }));

    const simulation = d3
      .forceSimulation(simNodes)
      .force(
        "link",
        d3
          .forceLink(simLinks)
          .id((d: any) => d.id)
          .distance(140)
      )
      .force("charge", d3.forceManyBody().strength(-400))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collision", d3.forceCollide().radius(35));

    const g = svg.append("g");

    // 缩放
    const zoom = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.2, 4])
      .on("zoom", (event) => {
        g.attr("transform", event.transform);
      });
    svg.call(zoom);

    // 先画连线
    const link = g
      .append("g")
      .attr("class", "links")
      .selectAll("line")
      .data(simLinks)
      .join("line")
      .attr("stroke", "#30363d")
      .attr("stroke-width", (d: any) => (d.type === "涉及概念" ? 2 : 1))
      .attr("stroke-opacity", 0.5)
      .attr("stroke-dasharray", (d: any) =>
        d.type?.startsWith("共享标签") ? "4 3" : null
      );

    // 连线标签（只显示概念相关连线）
    const linkLabel = g
      .append("g")
      .attr("class", "link-labels")
      .selectAll("text")
      .data(simLinks.filter((l: any) => l.type === "涉及概念"))
      .join("text")
      .text("涉及")
      .attr("font-size", 8)
      .attr("fill", "#484f58")
      .attr("text-anchor", "middle")
      .attr("dy", -4);

    // 节点组
    const node = g
      .append("g")
      .attr("class", "nodes")
      .selectAll("g")
      .data(simNodes)
      .join("g")
      .style("cursor", "grab")
      .call(
        d3
          .drag<SVGGElement, any>()
          .on("start", (event, d) => {
            if (!event.active) simulation.alphaTarget(0.3).restart();
            d.fx = d.x;
            d.fy = d.y;
          })
          .on("drag", (event, d) => {
            d.fx = event.x;
            d.fy = event.y;
          })
          .on("end", (event, d) => {
            if (!event.active) simulation.alphaTarget(0);
            d.fx = null;
            d.fy = null;
          })
      );

    // 圆形节点
    node
      .append("circle")
      .attr("r", (d: any) => (d.type === "concept" ? 7 : 9))
      .attr("fill", (d: any) => COLOR_MAP[d.type] || "#8b949e")
      .attr("stroke", "#0d1117")
      .attr("stroke-width", 2)
      .attr("class", "node-circle");

    // 节点标签
    node
      .append("text")
      .text((d: any) => {
        const label = d.label || d.id;
        return label.length > 12 ? label.slice(0, 11) + "…" : label;
      })
      .attr("x", 13)
      .attr("y", 4)
      .attr("font-size", (d: any) => (d.type === "concept" ? 10 : 9))
      .attr("fill", (d: any) => (d.type === "concept" ? "#f78166" : "#e6edf3"))
      .attr("font-family", "Inter, system-ui, sans-serif")
      .attr("class", "node-label");

    // tooltip: title
    node.append("title").text((d: any) => {
      let t = d.label || d.id;
      if (d.type === "note" && d.digestLevel !== undefined) {
        t += ` · 消化级别${d.digestLevel}`;
      }
      if (d.type === "note" && d.difficulty !== undefined) {
        t += ` · 难度${"⭐".repeat(d.difficulty)}`;
      }
      return t;
    });

    // 点击节点跳转
    node.on("click", (event: any, d: any) => {
      if (event.defaultPrevented) return; // 拖拽不触发点击
      if (d.type === "note") {
        window.open(`/notes/${encodeURIComponent(d.id)}`, "_blank");
      }
    });

    // tick
    simulation.on("tick", () => {
      link
        .attr("x1", (d: any) => d.source.x)
        .attr("y1", (d: any) => d.source.y)
        .attr("x2", (d: any) => d.target.x)
        .attr("y2", (d: any) => d.target.y);

      linkLabel
        .attr("x", (d: any) => (d.source.x + d.target.x) / 2)
        .attr("y", (d: any) => (d.source.y + d.target.y) / 2);

      node.attr("transform", (d: any) => `translate(${d.x},${d.y})`);
    });

    return () => {
      simulation.stop();
    };
  }, [graphData, loading]);

  // ---- 渲染 ----

  if (loading) {
    return (
      <div className="h-full flex items-center justify-center">
        <Loader2 className="w-6 h-6 text-accent-blue animate-spin" />
        <span className="ml-2 text-text-muted text-sm">加载知识图谱...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="text-center max-w-md">
          <p className="text-text-muted text-sm">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="relative h-full">
      {/* 统计信息 */}
      <div className="absolute top-3 left-3 flex gap-3 bg-bg-card/90 border border-border rounded-md px-3 py-1.5 text-xs z-10">
        <span className="text-text-muted">
          🟠 概念 <span className="text-text-primary font-mono">{stats.conceptCount}</span>
        </span>
        <span className="text-text-muted">
          🔵 笔记 <span className="text-text-primary font-mono">{stats.noteCount}</span>
        </span>
        <span className="text-text-muted">
          ─ 关联 <span className="text-text-primary font-mono">{stats.linkCount}</span>
        </span>
      </div>

      {/* 控制按钮 */}
      <div className="absolute top-3 right-3 flex gap-1 z-10">
        <button
          onClick={() => {
            const svg = d3.select(svgRef.current!);
            svg
              .transition()
              .duration(300)
              .call(d3.zoom<SVGSVGElement, unknown>().transform as any, d3.zoomIdentity);
          }}
          className="p-1.5 bg-bg-card border border-border rounded-md text-text-muted hover:text-text-primary transition-colors"
          title="重置视图"
        >
          <RotateCcw className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* 图例 */}
      <div className="absolute bottom-3 right-3 flex gap-3 bg-bg-card/90 border border-border rounded-md px-3 py-1.5 text-xs z-10">
        {[
          { label: "概念", color: "#f78166" },
          { label: "笔记", color: "#58a6ff" },
        ].map(({ label, color }) => (
          <div key={label} className="flex items-center gap-1.5">
            <span
              className="w-2.5 h-2.5 rounded-full"
              style={{ backgroundColor: color }}
            />
            <span className="text-text-muted">{label}</span>
          </div>
        ))}
        <div className="flex items-center gap-1.5">
          <span className="w-4 border-t border-dashed border-[#30363d]" />
          <span className="text-text-muted">共享标签</span>
        </div>
      </div>

      <svg ref={svgRef} className="w-full h-full bg-bg-primary rounded-lg" />
    </div>
  );
}
