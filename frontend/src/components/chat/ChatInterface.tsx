import { useState, useRef, useEffect, useCallback } from "react";
import { Send, Sparkles, User, BookOpen, BrainCircuit, ChevronDown } from "lucide-react";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  thinking?: string;
  sources?: { slug: string; title: string }[];
  isThinking?: boolean;
  isStreaming?: boolean;
  showThinking?: boolean;
}

const API = "http://localhost:8002";

const HINTS = [
  "我最近学了哪些内容？",
  "帮我解释一下最近摄入的知识点",
  "给我推荐下一步该学什么",
  "生成本周学习摘要",
  "对比一下我最近学习的概念",
  "我有哪些知识缺口需要填补？",
];

const CHAT_KEY = "synapse_chat_msgs";

function loadChat(): Message[] {
  try { const d = JSON.parse(localStorage.getItem(CHAT_KEY) || "[]"); return d.slice(-50); } catch { return []; }
}
function saveChat(msgs: Message[]) {
  try { localStorage.setItem(CHAT_KEY, JSON.stringify(msgs.slice(-50))); } catch {}
}

export default function ChatInterface() {
  const [messages, setMessages] = useState<Message[]>(loadChat);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => { saveChat(messages); }, [messages]);
  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const simulateTyping = useCallback(async (msgId: string, fullText: string) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, isStreaming: true } : m))
    );
    let displayed = "";
    const chars = [...fullText];
    for (let i = 0; i < chars.length; i += 3) {
      displayed = chars.slice(0, i + 3).join("");
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msgId ? { ...m, content: displayed, isStreaming: i + 3 < chars.length } : m
        )
      );
      await new Promise((r) => setTimeout(r, 15));
    }
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, content: fullText, isStreaming: false } : m))
    );
  }, []);

  const sendMessage = async () => {
    if (!input.trim() || isLoading) return;

    const userMsg: Message = { id: crypto.randomUUID(), role: "user", content: input.trim() };
    const assistId = crypto.randomUUID();
    const assistMsg: Message = {
      id: assistId, role: "assistant", content: "",
      thinking: "", isThinking: true, showThinking: true,
    };

    setMessages((prev) => [...prev, userMsg, assistMsg]);
    setInput("");
    setIsLoading(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const thinkingPhrases = [
        "正在检索你的知识库...",
        "匹配相关概念和笔记...",
        "整理上下文...",
      ];
      for (const phrase of thinkingPhrases) {
        if (controller.signal.aborted) return;
        setMessages((prev) =>
          prev.map((m) => (m.id === assistId ? { ...m, thinking: phrase } : m))
        );
        await new Promise((r) => setTimeout(r, 400 + Math.random() * 300));
      }

      const resp = await fetch(`${API}/api/chat/send`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: userMsg.content, use_knowledge_base: true }),
        signal: controller.signal,
      });

      const data = await resp.json();

      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistId
            ? {
                ...m,
                thinking: `检索完成${data.context_used?.length ? ` · ${data.context_used.length} 篇相关笔记` : ""} (${data.memory_tier || "L1"} 记忆)`,
                isThinking: false,
              }
            : m
        )
      );

      if (data.response) {
        await simulateTyping(assistId, data.response);
      }

      if (data.context_used?.length > 0) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistId
              ? { ...m, sources: data.context_used.map((s: string) => ({ slug: s, title: s })) }
              : m
          )
        );
      }
    } catch (err: any) {
      if (err.name === "AbortError") return;
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistId
            ? { ...m, content: "连接失败。请确认后端 (http://localhost:8002) 是否运行。", isThinking: false, isStreaming: false }
            : m
        )
      );
    }
    setIsLoading(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const toggleThinking = (msgId: string) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, showThinking: !m.showThinking } : m))
    );
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto space-y-6 py-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center px-8">
            <div className="w-16 h-16 rounded-2xl bg-accent-blue/10 flex items-center justify-center mb-4">
              <Sparkles className="w-8 h-8 text-accent-blue" />
            </div>
            <h2 className="text-lg font-semibold mb-2">与 Synapse 对话</h2>
            <p className="text-text-muted text-sm max-w-md mb-6">
              你的第二大脑。AI 自动检索知识库，在对话中引用你的笔记。
            </p>
            <div className="grid grid-cols-2 gap-2 max-w-lg w-full">
              {HINTS.map((hint) => (
                <button
                  key={hint}
                  onClick={() => { setInput(hint); inputRef.current?.focus(); }}
                  className="text-left px-3 py-2.5 bg-bg-card border border-border rounded-lg text-xs text-text-secondary hover:text-text-primary hover:border-accent-blue transition-colors"
                >
                  {hint}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`flex gap-3 px-6 ${msg.role === "user" ? "justify-end" : ""}`}>
            <div className={`flex gap-3 max-w-[85%] ${msg.role === "user" ? "flex-row-reverse" : ""}`}>
              <div
                className={`w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 ${
                  msg.role === "assistant" ? "bg-accent-blue/10 text-accent-blue" : "bg-accent-warm/10 text-accent-warm"
                }`}
              >
                {msg.role === "assistant" ? <Sparkles className="w-3.5 h-3.5" /> : <User className="w-3.5 h-3.5" />}
              </div>

              <div className="space-y-2 min-w-0">
                <div className="text-xs text-text-muted">{msg.role === "assistant" ? "Synapse" : "你"}</div>

                {/* Thinking — DeepSeek style collapsible */}
                {msg.isThinking && msg.thinking && (
                  <div className="bg-bg-card border border-border rounded-lg px-4 py-3">
                    <button onClick={() => toggleThinking(msg.id)} className="flex items-center gap-2 text-xs text-text-muted hover:text-text-secondary transition-colors w-full">
                      <BrainCircuit className="w-3.5 h-3.5 animate-pulse" />
                      <span>思考中...</span>
                      <ChevronDown className={`w-3 h-3 ml-auto transition-transform ${msg.showThinking ? "rotate-180" : ""}`} />
                    </button>
                    {msg.showThinking && (
                      <div className="mt-2 text-xs text-text-muted animate-pulse">{msg.thinking}</div>
                    )}
                  </div>
                )}

                {/* Response */}
                {(msg.content || msg.isStreaming) && (
                  <div
                    className={`prose prose-sm max-w-none rounded-lg px-4 py-3 ${
                      msg.role === "user"
                        ? "bg-accent-blue/10 text-text-primary"
                        : "bg-bg-card border border-border text-text-primary"
                    }`}
                  >
                    <div className="whitespace-pre-wrap text-sm leading-relaxed">
                      {msg.content}
                      {msg.isStreaming && (
                        <span className="inline-block w-1.5 h-4 bg-accent-blue ml-0.5 align-text-bottom animate-pulse" />
                      )}
                    </div>
                  </div>
                )}

                {/* Sources */}
                {msg.sources && msg.sources.length > 0 && (
                  <div className="flex gap-1.5 flex-wrap">
                    {msg.sources.map((s) => (
                      <a key={s.slug} href={`/notes/${s.slug}`}
                        className="inline-flex items-center gap-1 px-2 py-0.5 bg-bg-primary border border-border rounded text-xs text-accent-blue hover:bg-bg-hover transition-colors"
                      >
                        <BookOpen className="w-3 h-3" />{s.title}
                      </a>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="border-t border-border px-6 py-4 bg-bg-card flex-shrink-0">
        <div className="max-w-3xl mx-auto flex gap-3">
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="向你的第二大脑提问... (Enter 发送)"
            disabled={isLoading}
            className="flex-1 px-4 py-2.5 bg-bg-primary border border-border rounded-lg text-sm text-text-primary placeholder-text-muted focus:outline-none focus:border-accent-blue transition-colors disabled:opacity-50"
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim() || isLoading}
            className="p-2.5 bg-accent-blue text-white rounded-lg hover:opacity-90 transition-opacity disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? (
              <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
