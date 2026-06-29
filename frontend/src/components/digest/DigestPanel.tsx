import { useState, useEffect } from "react";
import { Brain, Send, CheckCircle2, Loader2, ChevronDown } from "lucide-react";

const API = "http://localhost:8002";

interface QAItem { question: string; answer: string; level: number; evaluation: string; }
interface NoteItem { slug: string; title: string; summary: string; tags: string[]; difficulty: number; digest_level: number; status: string; }

export default function DigestPanel() {
  const [notes, setNotes] = useState<NoteItem[]>([]);
  const [selectedSlug, setSelectedSlug] = useState("");
  const DIGEST_KEY = "synapse_digest_state";
  const loadDigest = () => { try { return JSON.parse(localStorage.getItem(DIGEST_KEY) || "{}"); } catch { return {}; } };
  const saveDigest = (s: any) => { try { localStorage.setItem(DIGEST_KEY, JSON.stringify(s)); } catch {} };
  const saved = loadDigest();

  const [depth, setDepth] = useState<"quick" | "full">(saved.depth || "quick");
  const [currentQuestion, setCurrentQuestion] = useState(saved.currentQuestion || "");
  const [currentLevel, setCurrentLevel] = useState(saved.currentLevel || 0);
  const [answer, setAnswer] = useState("");
  const [code, setCode] = useState("");
  const [history, setHistory] = useState<QAItem[]>(saved.history || []);
  const [isLoading, setIsLoading] = useState(false);
  const [isComplete, setIsComplete] = useState(false);
  const [conclusion, setConclusion] = useState("");
  const [evaluation, setEvaluation] = useState("");
  const [loadingNotes, setLoadingNotes] = useState(true);

  useEffect(() => {
    fetch(`${API}/api/retrieval/notes`)
      .then((r) => r.json())
      .then((data) => {
        setNotes(data || []);
        setLoadingNotes(false);
        // Auto-select from URL params
        const params = new URLSearchParams(window.location.search);
        const slugParam = params.get("slug");
        if (slugParam && (data || []).some((n: NoteItem) => n.slug === slugParam)) {
          setSelectedSlug(slugParam);
        }
      })
      .catch(() => setLoadingNotes(false));
  }, []);

  // Persist digest state
  useEffect(() => {
    saveDigest({ depth, currentQuestion, currentLevel, history, selectedSlug });
  }, [depth, currentQuestion, currentLevel, history, selectedSlug]);

  const selectedNote = notes.find((n) => n.slug === selectedSlug);

  const startDigest = async () => {
    if (!selectedSlug) return;
    setIsLoading(true);
    setIsComplete(false);
    setHistory([]);
    setEvaluation("");
    setConclusion("");
    try {
      const resp = await fetch(`${API}/api/digest/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note_slug: selectedSlug, depth }),
      });
      const data = await resp.json();
      setCurrentQuestion(data.question);
      setCurrentLevel(data.current_level);
    } catch {
      // ignore
    }
    setIsLoading(false);
  };

  const submitAnswer = async () => {
    if (!answer.trim()) return;
    setIsLoading(true);
    const newHistory = [...history, { question: currentQuestion, answer, level: currentLevel, evaluation: "" }];
    setHistory(newHistory);
    setAnswer("");
    setCode("");
    try {
      const resp = await fetch(`${API}/api/digest/respond`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note_slug: selectedSlug, answer, code_experiment: code || null, current_question: currentQuestion }),
      });
      const data = await resp.json();
      setCurrentQuestion(data.question);
      setCurrentLevel(data.current_level);
      setEvaluation(data.evaluation);
      setIsComplete(data.is_complete);
      setConclusion(data.conclusion);
    } catch {
      // ignore
    }
    setIsLoading(false);
  };

  return (
    <div className="grid grid-cols-3 gap-6">
      <div className="col-span-1 space-y-4">
        {/* Note selector */}
        <div className="bg-bg-card border border-border rounded-lg p-4 space-y-3">
          <h2 className="text-sm font-semibold">选择知识点</h2>

          {loadingNotes ? (
            <div className="flex items-center gap-2 text-sm text-text-muted">
              <Loader2 className="w-4 h-4 animate-spin" /> 加载中...
            </div>
          ) : (
            <select
              value={selectedSlug}
              onChange={(e) => { setSelectedSlug(e.target.value); setIsComplete(false); setHistory([]); }}
              className="w-full px-3 py-2 bg-bg-primary border border-border rounded-md text-sm text-text-primary"
            >
              <option value="">-- 选择已摄入的文档 --</option>
              {notes.map((n) => (
                <option key={n.slug} value={n.slug}>
                  {n.title} {n.digest_level > 0 ? `(已消化 级别${n.digest_level})` : "(未消化)"}
                </option>
              ))}
              {notes.length === 0 && <option disabled>暂无文档，请先在"知识摄入"添加</option>}
            </select>
          )}

          {selectedNote && (
            <div className="text-xs text-text-muted space-y-1 bg-bg-primary p-2 rounded">
              <p>标签: {selectedNote.tags?.join(", ") || "无"}</p>
              <p>难度: {"⭐".repeat(selectedNote.difficulty)}</p>
              <p>消化进度: 级别{selectedNote.digest_level}/4</p>
            </div>
          )}

          <div className="flex gap-2">
            <button
              onClick={() => setDepth("quick")}
              className={`flex-1 py-2 rounded-md text-xs font-medium transition-colors ${
                depth === "quick" ? "bg-accent-blue text-white" : "border border-border text-text-secondary hover:bg-bg-hover"
              }`}
            >
              快速 (级别1-2)
            </button>
            <button
              onClick={() => setDepth("full")}
              className={`flex-1 py-2 rounded-md text-xs font-medium transition-colors ${
                depth === "full" ? "bg-accent-warm text-white" : "border border-border text-text-secondary hover:bg-bg-hover"
              }`}
            >
              深入 (全4级)
            </button>
          </div>

          <button
            onClick={startDigest}
            disabled={!selectedSlug || isLoading}
            className="w-full py-2 bg-accent-blue text-white rounded-md text-sm font-medium hover:opacity-90 disabled:opacity-50 transition-opacity"
          >
            开始消化
          </button>
        </div>

        <div className="bg-bg-card border border-border rounded-lg p-4">
          <h2 className="text-sm font-semibold mb-2">当前进度</h2>
          <div className="text-xs text-text-muted space-y-1">
            <p>提问深度: 级别 {currentLevel}/4</p>
            <p>已回答: {history.length} 题</p>
            <p>状态: {isComplete ? "✅ 完成" : isLoading ? "⏳ AI 思考中..." : history.length > 0 ? "等待回答" : "未开始"}</p>
          </div>
        </div>
      </div>

      {/* Q&A area */}
      <div className="col-span-2 space-y-4">
        {!selectedSlug ? (
          <div className="bg-bg-card border border-border rounded-lg p-6 flex items-center justify-center text-text-muted text-sm h-64">
            <div className="text-center">
              <Brain className="w-10 h-10 text-text-muted mx-auto mb-3" />
              <p>在左侧下拉菜单中选择一个已摄入的文档</p>
              <p className="mt-1 text-xs">AI 会用苏格拉底式提问引导你深入理解</p>
            </div>
          </div>
        ) : currentQuestion ? (
          <>
            <div className="bg-bg-card border border-border rounded-lg p-5">
              <div className="flex items-start gap-3">
                <Brain className="w-5 h-5 text-accent-warm mt-0.5 flex-shrink-0" />
                <div>
                  <span className="px-1.5 py-0.5 bg-accent-warm/10 rounded text-xs text-accent-warm font-mono">级别 {currentLevel}</span>
                  <p className="mt-1 text-text-primary">{currentQuestion}</p>
                </div>
              </div>
            </div>
            {evaluation && (
              <div className="bg-bg-primary border border-accent-success/30 rounded-lg p-3">
                <p className="text-sm text-accent-success">{evaluation}</p>
              </div>
            )}
            {isComplete ? (
              <div className="bg-bg-card border border-accent-success rounded-lg p-5 text-center">
                <CheckCircle2 className="w-12 h-12 text-accent-success mx-auto mb-3" />
                <h3 className="font-semibold mb-2">深度理解达成！</h3>
                <p className="text-text-muted text-sm">{conclusion}</p>
              </div>
            ) : (
              <div className="bg-bg-card border border-border rounded-lg p-4 space-y-3">
                <textarea value={answer} onChange={(e) => setAnswer(e.target.value)}
                  placeholder="输入你的思考..." rows={3}
                  className="w-full px-4 py-2.5 bg-bg-primary border border-border rounded-md text-sm text-text-primary placeholder-text-muted resize-none focus:outline-none focus:border-accent-blue"
                />
                <details className="text-xs text-text-muted">
                  <summary className="cursor-pointer hover:text-text-secondary">+ 提交代码实验</summary>
                  <textarea value={code} onChange={(e) => setCode(e.target.value)}
                    placeholder="# 你的代码" rows={4}
                    className="w-full mt-2 px-3 py-2 bg-bg-primary border border-border rounded-md text-xs text-text-primary font-mono resize-none focus:outline-none focus:border-accent-blue"
                  />
                </details>
                <div className="flex justify-between items-center">
                  <span className="text-xs text-text-muted">Ctrl+Enter 快捷提交</span>
                  <button onClick={submitAnswer} disabled={!answer.trim() || isLoading}
                    className="flex items-center gap-2 px-4 py-2 bg-accent-warm text-white rounded-md text-sm font-medium hover:opacity-90 disabled:opacity-50 transition-opacity">
                    {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}回答
                  </button>
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="bg-bg-card border border-border rounded-lg p-6 flex items-center justify-center text-text-muted text-sm h-64">
            <div className="text-center">
              <p>已选择: {selectedNote?.title}</p>
              <button onClick={startDigest} className="mt-3 px-4 py-2 bg-accent-blue text-white rounded-md text-sm">开始对话</button>
            </div>
          </div>
        )}

        {history.length > 0 && (
          <div className="bg-bg-card border border-border rounded-lg p-4">
            <h2 className="text-sm font-semibold mb-3">思考记录</h2>
            <div className="space-y-2 max-h-48 overflow-y-auto">
              {history.map((item, i) => (
                <div key={i} className="p-2 bg-bg-primary rounded-md text-sm">
                  <span className="text-xs text-accent-warm font-mono">级别{item.level}</span>
                  <span className="text-xs text-text-muted ml-1">问：{item.question}</span>
                  <p className="text-text-primary text-xs mt-0.5">答：{item.answer}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
