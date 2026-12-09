import {
  Activity, BarChart3, BookOpen, Boxes, Brain, CalendarClock, Database, FlaskConical, GitBranch, LayoutDashboard,
  Menu, Microscope, Settings, X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useApp } from "../state";
import { Callout } from "./ui";

export const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/adaption", label: "Adaption Lab", icon: FlaskConical },
  { to: "/datasets", label: "Dataset Explorer", icon: Database },
  { to: "/models", label: "Model Studio", icon: Boxes },
  { to: "/research", label: "Research Intelligence", icon: Brain },
  { to: "/graph", label: "Knowledge Graph", icon: GitBranch },
  { to: "/evidence", label: "Evidence Explorer", icon: Microscope },
  { to: "/evaluation", label: "Evaluation Center", icon: BarChart3 },
  { to: "/reports", label: "Reports & Releases", icon: BookOpen },
  { to: "/timeline", label: "Project Timeline", icon: CalendarClock },
  { to: "/settings", label: "Settings", icon: Settings },
];

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { health } = useApp();
  return (
    <nav aria-label="Main" className="flex h-full flex-col gap-1 p-4">
      <div className="mb-6 flex items-center gap-3 px-2">
        <div className="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-violet-900/40">
          <Activity size={18} className="text-white" />
        </div>
        <div>
          <div className="text-sm font-semibold text-white">ThreadMind</div>
          <div className="text-[11px] text-slate-400">Research Intelligence Platform</div>
        </div>
      </div>
      {NAV.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to === "/"} onClick={onNavigate}
          className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${isActive
            ? "bg-gradient-to-r from-blue-600/25 to-violet-600/10 text-white ring-1 ring-blue-500/30"
            : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-100"}`}>
          <Icon size={16} />{label}
        </NavLink>
      ))}
      <div className="mt-auto rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-[11px] text-slate-400">
        <div className="mb-1 font-medium text-slate-300">Mode</div>
        {health ? (health.inference_backend === "configured" ? "Live inference" : "Demo · recorded outputs") : "API offline"}
      </div>
    </nav>
  );
}

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { snapshotError } = useApp();
  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,_#111a33_0%,_#070b14_60%)]">
      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-slate-800/80 bg-slate-950/70 backdrop-blur lg:block">
        <Sidebar />
      </aside>
      <div className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-800 bg-slate-950/80 px-4 py-3 backdrop-blur lg:hidden">
        <span className="text-sm font-semibold text-white">ThreadMind</span>
        <button aria-label="Open menu" onClick={() => setOpen(true)} className="rounded-md p-1.5 text-slate-300 hover:bg-slate-800"><Menu size={20} /></button>
      </div>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true">
          <div className="absolute inset-0 bg-black/60" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-72 border-r border-slate-800 bg-slate-950">
            <button aria-label="Close menu" onClick={() => setOpen(false)} className="absolute right-3 top-3 rounded-md p-1 text-slate-400 hover:bg-slate-800"><X size={18} /></button>
            <Sidebar onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}
      <main className="px-4 py-6 sm:px-6 lg:ml-64 lg:px-10 lg:py-8">
        <div className="mx-auto max-w-7xl">
          {snapshotError && <div className="mb-6"><Callout tone="error" title="API not reachable">{snapshotError}</Callout></div>}
          <Outlet />
        </div>
      </main>
    </div>
  );
}
