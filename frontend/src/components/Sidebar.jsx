import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import {
  LayoutDashboard,
  Ship,
  FileUp,
  MessageSquareText,
  BarChart3,
  LogOut,
  Compass,
} from "lucide-react";

const links = [
  { to: "/dashboard", label: "Fleet Command", icon: LayoutDashboard, id: "nav-dashboard" },
  { to: "/upload", label: "Analyze Report", icon: FileUp, id: "nav-upload" },
  { to: "/chat", label: "PARIS AI", icon: MessageSquareText, id: "nav-chat" },
  { to: "/analytics", label: "Analytics", icon: BarChart3, id: "nav-analytics" },
];

export default function Sidebar() {
  const { user, logout } = useAuth();
  const nav = useNavigate();

  return (
    <aside
      className="w-64 shrink-0 border-r border-white/10 flex flex-col relative z-10"
      style={{ background: "#060B19" }}
      data-testid="sidebar"
    >
      <div className="px-5 py-6 border-b border-white/10">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-sm flex items-center justify-center" style={{ background: "#D4AF37" }}>
            <Compass size={20} color="#060B19" strokeWidth={2.5} />
          </div>
          <div>
            <div className="font-display font-black text-lg leading-none">PARIS</div>
            <div className="font-label mt-1" style={{ letterSpacing: "0.25em" }}>Compliance AI</div>
          </div>
        </div>
      </div>

      <nav className="flex-1 py-4">
        {links.map((l) => (
          <NavLink
            key={l.to}
            to={l.to}
            data-testid={l.id}
            className={({ isActive }) =>
              `flex items-center gap-3 px-5 py-3 text-sm font-medium transition-colors border-l-2 ${
                isActive
                  ? "text-slate-50 border-[#D4AF37] bg-[#0D1526]"
                  : "text-slate-400 border-transparent hover:text-slate-50 hover:bg-[#0D1526]"
              }`
            }
          >
            <l.icon size={17} />
            {l.label}
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-white/10 text-xs">
        <div className="mb-3">
          <div className="font-label mb-1">Operator</div>
          <div className="font-mono text-slate-50 truncate" data-testid="user-name">{user?.name}</div>
          <div className="font-mono text-slate-400 text-[10px] uppercase tracking-wider mt-0.5" data-testid="user-role">
            {user?.role?.replace("_", " ")}
          </div>
        </div>
        <button
          data-testid="logout-btn"
          onClick={async () => { await logout(); nav("/login"); }}
          className="btn-ghost w-full flex items-center justify-center gap-2"
        >
          <LogOut size={14} /> Log out
        </button>
      </div>
    </aside>
  );
}
