import { useState, useRef, useCallback, useEffect } from "react";
import { Upload, Link, Loader2, CheckCircle2, XCircle, Clock, History } from "lucide-react";

interface IntakeItem {
  id: string;
  url: string;
  sourceType: string;
  channel: string;
  status: "pending" | "processing" | "done" | "failed";
  summary?: string;
  error?: string;
  ts: number;
}

const API = "http://localhost:8002";
const QUEUE_KEY = "synapse_intake_queue";

function loadQueue(): IntakeItem[] {
  try { return JSON.parse(localStorage.getItem(QUEUE_KEY) || "[]"); } catch { return []; }
}
function saveQueue(items: IntakeItem[]) {
  try { localStorage.setItem(QUEUE_KEY, JSON.stringify(items.slice(0, 50))); } catch {}
}

export default function IntakePanel() {
  const [url, setUrl] = useState("");
  const [sourceType, setSourceType] = useState("web");
  const [items, setItems] = useState<IntakeItem[]>(loadQueue);
  const [history, setHistory] = useState<IntakeItem[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Load history from backend on mount
  useEffect(() => {
    fetch(`${API}/api/intake/queue`)
      .then(r => r.json())
      .then((data: any[]) => {
        const hist = data.map((d: any) => ({
          id: d.id,
          url: d.source_url || "",
          sourceType: d.source_type || "web",
          channel: d.channel || "instant",
          status: d.status || "done",
          summary: d.summary || "",
          error: d.error_message || "",
          ts: Date.now() - 86400000, // mark as 1 day old
        }));
        setHistory(hist);
      })
      .catch(() => {});
  }, [items.filter(i => i.status === "done").length]);

  // Persist current queue
  useEffect(() => { saveQueue(items); }, [items]);

  const updateItem = (id: string, update: Partial<IntakeItem>) => {
    setItems(prev => {
      const next = prev.map(i => i.id === id ? { ...i, ...update } : i);
      return next;
    });
  };

  const submitUrl = useCallback(async (targetUrl: string, type: string, channel: string) => {
    const id = crypto.randomUUID();
    const item: IntakeItem = { id, url: targetUrl, sourceType: type, channel, status: "processing", ts: Date.now() };
    setItems((prev) => [item, ...prev]);

    try {
      const resp = await fetch(`${API}/api/intake/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: targetUrl, source_type: type, channel }),
      });
      const data = await resp.json();
      pollStatus(data.id, id);
    } catch {
      updateItem(id, { status: "failed", error: "提交失败" });
    }
  }, []);

  const pollStatus = async (serverId: string, localId: string) => {
    for (let attempt = 0; attempt < 20; attempt++) {
      const delay = attempt < 3 ? 1500 : 3000;
      await new Promise((r) => setTimeout(r, delay));
      try {
        const resp = await fetch(`${API}/api/intake/status/${serverId}`);
        const data = await resp.json();
        if (data.status === "done") {
          updateItem(localId, { status: "done", summary: data.summary });
          return;
        }
        if (data.status === "failed") {
          updateItem(localId, { status: "failed", error: data.error_message });
          return;
        }
      } catch {
        if (attempt > 5) { updateItem(localId, { status: "failed", error: "无法获取处理状态" }); return; }
      }
    }
    updateItem(localId, { status: "failed", error: "处理超时" });
  };

  const dismissItem = (id: string) => {
    setItems((prev) => prev.filter((i) => i.id !== id));
  };
  const clearAllDone = () => {
    setItems((prev) => prev.filter(i => i.status === "processing" || i.status === "pending"));
  };

  const handleSubmit = () => {
    if (!url.trim()) return;
    submitUrl(url.trim(), sourceType, "instant");
    setUrl("");
  };

  const uploadFile = async (file: File) => {
    const id = crypto.randomUUID();
    const item: IntakeItem = { id, url: file.name, sourceType: "pdf", channel: "instant", status: "processing", ts: Date.now() };
    setItems((prev) => [item, ...prev]);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const resp = await fetch(`${API}/api/intake/upload`, { method: "POST", body: formData });
      const data = await resp.json();
      pollStatus(data.id, id);
    } catch {
      updateItem(id, { status: "failed", error: "上传失败" });
    }
  };

  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    const files = e.dataTransfer.files;
    if (files.length === 0) return;

    for (const file of files) {
      if (file.type === "application/pdf" || file.name.endsWith(".pdf") || file.name.endsWith(".md")) {
        uploadFile(file);
      }
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files) return;
    for (const file of files) {
      uploadFile(file);
    }
  };

  return (
    <div className="space-y-6">
      {/* URL input */}
      <div className="bg-bg-card border border-border rounded-lg p-4 space-y-3">
        <div className="flex gap-2">
          <div className="flex-1 flex gap-2">
            <div className="relative flex-1">
              <Link className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-muted" />
              <input
                type="text"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
                placeholder="粘贴文章链接 / arXiv URL / DOI..."
                className="w-full pl-9 pr-4 py-2.5 bg-bg-primary border border-border rounded-md text-sm text-text-primary placeholder-text-muted focus:outline-none focus:border-accent-blue"
              />
            </div>
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value)}
              className="px-3 py-2.5 bg-bg-primary border border-border rounded-md text-sm text-text-primary"
            >
              <option value="web">网页</option>
              <option value="arxiv">arXiv</option>
              <option value="pdf">PDF</option>
              <option value="youtube">YouTube</option>
            </select>
          </div>
          <button
            onClick={handleSubmit}
            disabled={!url.trim()}
            className="px-5 py-2.5 bg-accent-blue text-white rounded-md text-sm font-medium hover:opacity-90 disabled:opacity-50 transition-opacity"
          >
            即时处理
          </button>
          <button
            onClick={() => url.trim() && submitUrl(url.trim(), sourceType, "read_later")}
            disabled={!url.trim()}
            className="px-5 py-2.5 border border-border rounded-md text-sm text-text-secondary hover:bg-bg-hover disabled:opacity-50 transition-colors"
          >
            加入队列
          </button>
        </div>
      </div>

      {/* Drag & drop area */}
      <div
        onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleFileDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
          isDragging ? "border-accent-blue bg-accent-blue/5" : "border-border hover:border-accent-blue/50"
        }`}
      >
        <input ref={fileInputRef} type="file" accept=".pdf,.md" className="hidden" onChange={handleFileSelect} multiple />
        <Upload className="w-8 h-8 text-text-muted mx-auto mb-2" />
        <p className="text-sm text-text-muted">拖拽 PDF / Markdown 文件到此处</p>
        <p className="text-xs text-text-muted mt-1">或点击选择文件</p>
      </div>

      {/* Processing list */}
      {items.length > 0 && (
        <div className="bg-bg-card border border-border rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold">处理队列</h2>
            {items.some(i => i.status === "done" || i.status === "failed") && (
              <button onClick={clearAllDone} className="text-xs text-text-muted hover:text-text-primary">清除已完成</button>
            )}
          </div>
          <div className="space-y-2">
            {items.map((item) => (
              <div key={item.id} className="flex items-center gap-3 p-2 bg-bg-primary rounded-md">
                {item.status === "processing" && <Loader2 className="w-4 h-4 text-accent-blue animate-spin" />}
                {item.status === "done" && <CheckCircle2 className="w-4 h-4 text-accent-success" />}
                {item.status === "failed" && <XCircle className="w-4 h-4 text-accent-danger" />}
                {item.status === "pending" && <Clock className="w-4 h-4 text-accent-warning" />}
                <div className="flex-1 min-w-0">
                  <p className="text-sm truncate">{item.url}</p>
                  {item.summary && <p className="text-xs text-text-muted truncate">{item.summary}</p>}
                  {item.error && <p className="text-xs text-accent-danger">{item.error}</p>}
                </div>
                <span className="text-xs text-text-muted">
                  {item.status === "processing" ? "处理中..." : item.status === "done" ? "完成" : item.status === "failed" ? "失败" : "排队中"}
                </span>
                {(item.status === "done" || item.status === "failed") && (
                  <button onClick={() => dismissItem(item.id)} className="text-text-muted hover:text-text-primary text-xs">✕</button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Historical records */}
      {history.length > 0 && (
        <div className="bg-bg-card border border-border rounded-lg p-4">
          <button
            onClick={() => setShowHistory(!showHistory)}
            className="flex items-center gap-2 text-sm font-semibold hover:text-text-primary transition-colors w-full"
          >
            <History className="w-4 h-4" />
            历史摄入记录 ({history.length})
            <span className="text-xs text-text-muted ml-auto">{showHistory ? "收起 ▲" : "展开 ▼"}</span>
          </button>
          {showHistory && (
            <div className="space-y-2 mt-3">
              {history.map((item) => (
                <div key={item.id} className="flex items-center gap-3 p-2 bg-bg-primary rounded-md">
                  {item.status === "done" && <CheckCircle2 className="w-4 h-4 text-accent-success flex-shrink-0" />}
                  {item.status === "failed" && <XCircle className="w-4 h-4 text-accent-danger flex-shrink-0" />}
                  <div className="flex-1 min-w-0">
                    <p className="text-sm truncate">{item.url.split("/").pop() || item.url}</p>
                    {item.summary && <p className="text-xs text-text-muted truncate">{item.summary}</p>}
                  </div>
                  <span className="text-xs text-text-muted flex-shrink-0">{item.status === "done" ? "完成" : "失败"}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
