import { useState, useEffect } from "react";
import { FileText, Link2, Brain, Download, Loader2 } from "lucide-react";

const API = "http://localhost:8002";

interface Overview {
  notes_count: number; concepts_count: number;
  pending_digest: number; weekly_intake: number;
}

interface NoteItem { slug: string; title: string; digest_level: number; created_at: string; }

export default function DashboardWidget() {
  const [data, setData] = useState<Overview | null>(null);
  const [allNotes, setAllNotes] = useState<NoteItem[]>([]);
  const [concepts, setConcepts] = useState<{name: string; notes: string[]}[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchData = () => {
    Promise.all([
      fetch(`${API}/api/dashboard/overview`).then(r => r.json()),
      fetch(`${API}/api/retrieval/notes`).then(r => r.json()),
      fetch(`${API}/api/dashboard/concepts`).then(r => r.json()),
    ]).then(([overview, notes, conceptsData]) => {
      setData(overview);
      setAllNotes(notes || []);
      setConcepts(conceptsData || []);
    }).catch(() => {}).finally(() => setLoading(false));
  };

  useEffect(() => { fetchData(); const i = setInterval(fetchData, 5000); return () => clearInterval(i); }, []);

  const cards = [
    { label: "笔记总数", value: data?.notes_count ?? "-", icon: FileText, color: "text-accent-blue" },
    { label: "概念节点", value: data?.concepts_count ?? "-", icon: Link2, color: "text-accent-success" },
    { label: "待消化", value: data?.pending_digest ?? "-", icon: Brain, color: data && data.pending_digest > 0 ? "text-accent-warm" : "text-accent-success" },
    { label: "本周摄入", value: data?.weekly_intake ?? "-", icon: Download, color: "text-accent-blue" },
  ];

  const pendingNotes = allNotes.filter(n => n.digest_level === 0);

  return (
    <div className="space-y-6">
      <style>{`
        .scrollbar-hide {
          -ms-overflow-style: none;
          scrollbar-width: none;
        }
        .scrollbar-hide::-webkit-scrollbar {
          display: none;
        }
      `}</style>
      <div className="grid grid-cols-4 gap-4">
        {cards.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-bg-card border border-border rounded-lg p-4">
            <div className="flex items-center gap-2 mb-2">
              <Icon className={`w-5 h-5 ${color}`} />
              <span className="text-text-muted text-xs">{label}</span>
            </div>
            <div className="text-2xl font-semibold font-mono">
              {loading ? <Loader2 className="w-5 h-5 animate-spin text-text-muted" /> : value}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* All notes */}
        <div className="bg-bg-card border border-border rounded-lg p-4">
          <h2 className="text-sm font-semibold mb-3">全部笔记 ({allNotes.length})</h2>
          {loading ? <Loader2 className="w-4 h-4 animate-spin text-text-muted" /> :
            allNotes.length === 0 ? (
              <p className="text-text-muted text-sm">暂无笔记，去<a href="/intake" className="text-accent-blue underline">知识摄入</a>添加</p>
            ) : (
              <div className="space-y-1 max-h-[500px] overflow-y-auto scrollbar-hide">
                {allNotes.map(n => (
                  <div key={n.slug} className="flex items-center justify-between py-1.5 border-b border-border-subtle last:border-0">
                    <a href={`/notes/${encodeURIComponent(n.slug)}`} className="text-accent-blue text-sm hover:underline truncate flex-1 mr-2">{n.title}</a>
                    <span className={`text-xs flex-shrink-0 ${n.digest_level > 0 ? 'text-accent-success' : 'text-accent-warning'}`}>
                      {n.digest_level > 0 ? `级别${n.digest_level}` : "未消化"}
                    </span>
                  </div>
                ))}
              </div>
            )}
        </div>

        {/* Pending digest */}
        <div className="bg-bg-card border border-border rounded-lg p-4">
          <h2 className="text-sm font-semibold mb-3">待消化 ({pendingNotes.length})</h2>
          {loading ? <Loader2 className="w-4 h-4 animate-spin text-text-muted" /> :
            pendingNotes.length === 0 ? (
              <p className="text-accent-success text-sm">全部已消化 ✅</p>
            ) : (
              <div className="space-y-1 max-h-[500px] overflow-y-auto scrollbar-hide">
                {pendingNotes.map(n => (
                  <div key={n.slug} className="flex items-center justify-between py-1.5 border-b border-border-subtle last:border-0">
                    <span className="text-sm text-accent-warning truncate flex-1 mr-2">{n.title}</span>
                    <a href={`/digest?slug=${encodeURIComponent(n.slug)}`} className="text-xs text-accent-blue hover:underline flex-shrink-0">去消化 →</a>
                  </div>
                ))}
              </div>
            )}
        </div>
      </div>

      {/* Concepts */}
      <div className="bg-bg-card border border-border rounded-lg p-4">
        <h2 className="text-sm font-semibold mb-3">概念节点 ({concepts.length})</h2>
        {loading ? <Loader2 className="w-4 h-4 animate-spin text-text-muted" /> :
          concepts.length === 0 ? <p className="text-text-muted text-sm">暂无</p> :
          <div className="flex flex-wrap gap-2">
            {concepts.map(c => (
              <div key={c.name} className="group relative">
                <span className="inline-block px-2.5 py-1 bg-bg-primary border border-border rounded-full text-xs text-accent-warm hover:border-accent-warm transition-colors cursor-default">
                  {c.name}
                </span>
                <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1 hidden group-hover:block z-10">
                  <div className="bg-bg-hover border border-border rounded-md px-3 py-2 text-xs text-text-secondary whitespace-nowrap shadow-lg">
                    {(c.notes || []).map(n => <div key={n}>{n}</div>)}
                  </div>
                </div>
              </div>
            ))}
          </div>
        }
      </div>
    </div>
  );
}
