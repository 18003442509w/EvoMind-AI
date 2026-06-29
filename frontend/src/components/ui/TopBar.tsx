import { Search } from "lucide-react";

export default function TopBar() {
  return (
    <header className="h-14 border-b border-border bg-bg-card flex items-center px-6 gap-4 flex-shrink-0">
      <div className="flex-1 max-w-lg relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-muted" />
        <input
          type="text"
          placeholder="搜索知识库..."
          className="w-full pl-9 pr-4 py-1.5 bg-bg-primary border border-border rounded-md text-sm text-text-primary placeholder-text-muted focus:outline-none focus:border-accent-blue transition-colors"
        />
      </div>
      <div className="flex items-center gap-3 text-text-muted text-sm">
        <a href="/dashboard" className="hover:text-text-primary transition-colors">
          状态: <span className="text-accent-success">●</span>
        </a>
      </div>
    </header>
  );
}
