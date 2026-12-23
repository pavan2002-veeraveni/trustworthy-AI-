import { useQuery } from "@tanstack/react-query";
import { Activity, BarChart3, BookOpen, CheckCircle2, Download, FlaskConical, LogOut, Menu, Moon, Radio, Search, Sparkles, Sun, Users, Wrench } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { Badge, Button, cn } from "../components/ui";
import { useAuth } from "../services/auth";
import type { Role } from "../types";

export const NAV: readonly [string, string, typeof BarChart3, readonly Role[]][] = [
  ["/", "Dashboard", BarChart3, ["admin", "developer", "end-user"]],
  ["/generate", "Generation", Sparkles, ["admin", "developer", "end-user"]],
  ["/validation", "Validation", CheckCircle2, ["admin", "developer"]],
  ["/repairs", "Repair history", Wrench, ["admin", "developer"]],
  ["/knowledge", "Knowledge base", BookOpen, ["admin", "developer", "end-user"]],
  ["/retrieval", "Retrieval", Search, ["admin", "developer", "end-user"]],
  ["/evaluation", "Hallucination", FlaskConical, ["admin", "developer"]],
  ["/streaming", "Streaming", Radio, ["admin", "developer", "end-user"]],
  ["/traces", "Agent traces", Activity, ["admin", "developer"]],
  ["/reports", "Reports", Download, ["admin", "developer", "end-user"]],
  ["/users", "Users & RBAC", Users, ["admin"]],
];

function storedTheme(): boolean {
  try { return localStorage.getItem("theme") === "dark"; } catch { return false; }
}

export default function AppLayout() {
  const { user, logout } = useAuth();
  const [dark, setDark] = useState(storedTheme);
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const health = useQuery({
    queryKey: ["health"], retry: false, refetchInterval: 30_000,
    queryFn: async () => {
      const response = await fetch(`${import.meta.env.VITE_API_URL ?? ""}/health`);
      if (!response.ok) throw new Error("unhealthy");
      return response.json() as Promise<{ model: string; simulated: boolean }>;
    },
  });
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch { /* preference only */ }
  }, [dark]);
  useEffect(() => setOpen(false), [pathname]);

  const visibleNav = NAV.filter(([, , , roles]) => user && roles.includes(user.role));

  return (
    <div className="min-h-screen lg:flex">
      <aside className={cn("border-r border-line bg-card p-3 lg:block lg:w-56 lg:shrink-0", open ? "block" : "hidden")}>
        <p className="mb-4 px-2 font-bold">Trustworthy GenAI</p>
        <nav className="space-y-1">
          {visibleNav.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end className={({ isActive }) => cn("flex items-center gap-2 rounded-md px-2 py-2 text-sm", isActive ? "bg-primary text-primary-fg" : "hover:bg-bg")}>
              <Icon size={16} />{label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex flex-wrap items-center gap-3 border-b border-line bg-card px-4 py-2">
          <Button variant="ghost" size="sm" className="lg:hidden" aria-label="Toggle menu" onClick={() => setOpen(!open)}><Menu size={18} /></Button>
          <h1 className="font-semibold">{NAV.find(([to]) => to === pathname)?.[1]}</h1>
          <span className="ml-auto flex items-center gap-2">
            {health.isError && <Badge value="error" title="Backend unreachable" />}
            {health.data && <Badge value={health.data.simulated ? "MOCK: simulated results" : health.data.model} className={health.data.simulated ? "text-warn" : ""} />}
            {user && (
              <span className="flex items-center gap-1.5 rounded-md border border-line bg-bg px-2 py-1 text-xs">
                <span className="font-medium">{user.username}</span>
                <span className="font-mono text-primary">({user.role})</span>
              </span>
            )}
            <Button variant="ghost" size="sm" aria-label="Sign out" title="Sign out" onClick={() => logout()}><LogOut size={16} /></Button>
            <Button variant="ghost" size="sm" aria-label="Toggle dark mode" onClick={() => setDark(!dark)}>{dark ? <Sun size={16} /> : <Moon size={16} />}</Button>
          </span>
        </header>
        <main className="p-4"><Outlet /></main>
      </div>
    </div>
  );
}
