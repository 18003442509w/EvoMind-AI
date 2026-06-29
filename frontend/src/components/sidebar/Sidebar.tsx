import { Brain, Download, MessageCircle, Search, TrendingUp, GitGraph, LayoutDashboard, Settings, FlaskConical } from "lucide-react";

const navItems = [
  { icon: LayoutDashboard, label: "仪表盘", href: "/" },
  { icon: Download, label: "知识摄入", href: "/intake" },
  { icon: Brain, label: "消化思考", href: "/digest" },
  { icon: MessageCircle, label: "AI 对话", href: "/chat" },
  { icon: GitGraph, label: "知识图谱", href: "/graph" },
  { icon: Search, label: "全站检索", href: "/search" },
  { icon: TrendingUp, label: "学习周报", href: "/weekly" },
  { icon: FlaskConical, label: "系统状态", href: "/dashboard" },
  { icon: Settings, label: "设置", href: "/settings" },
];

export default function Sidebar() {
  return (
    <aside className="w-64 flex-shrink-0 border-r border-border bg-bg-card flex flex-col">
      <div className="p-4 border-b border-border-subtle">
        <div className="flex items-center gap-2">
          <Brain className="w-6 h-6 text-accent-blue" />
          <span className="font-mono text-sm font-semibold text-accent-blue">Synapse</span>
        </div>
        <p className="text-text-muted text-xs mt-1">自进化AI知识库</p>
      </div>

      <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
        {navItems.map(({ icon: Icon, label, href }) => (
          <a
            key={href}
            href={href}
            className="flex items-center gap-3 px-3 py-2 rounded-md text-text-secondary hover:text-text-primary hover:bg-bg-hover transition-colors text-sm"
          >
            <Icon className="w-4 h-4" />
            {label}
          </a>
        ))}
      </nav>

      <div className="p-3 border-t border-border-subtle">
        <div className="flex items-center gap-2 text-xs text-text-muted">
          <span className="w-2 h-2 rounded-full bg-accent-success" />
          系统正常
        </div>
      </div>
    </aside>
  );
}
