import React, { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  PlusSquare,
  Microscope,
  History,
  GitCompare,
  FileText,
  BookOpen,
  Code2,
  Settings,
  Info,
  Menu,
  X,
  ChevronLeft,
  ChevronRight,
  ShieldAlert,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/inspections/new", label: "New Inspection", icon: PlusSquare },
  { to: "/results", label: "Analysis Results", icon: Microscope },
  { to: "/history", label: "Inspection History", icon: History },
  { to: "/compare", label: "Compare Inspections", icon: GitCompare },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/methodology", label: "Methodology", icon: BookOpen },
  { to: "/references", label: "GitHub References", icon: Code2 },
  { to: "/settings", label: "Settings", icon: Settings },
  { to: "/about", label: "About Project", icon: Info },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const currentItem =
    NAV_ITEMS.find((i) =>
      i.to === "/" ? location.pathname === "/" : location.pathname.startsWith(i.to)
    ) || { label: "Structural Inspection" };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#F5F6F8] text-[#1F2937]">
      {/* Mobile Header */}
      <header className="lg:hidden flex items-center justify-between px-4 h-14 bg-[#203647] text-white border-b border-[#162734] sticky top-0 z-40">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
            className="p-1.5 rounded hover:bg-white/10"
          >
            <Menu className="w-5 h-5" />
          </button>
          <div>
            <div className="text-sm font-semibold tracking-tight leading-none">CrackSHM</div>
            <div className="text-[11px] text-slate-300 leading-tight">{currentItem.label}</div>
          </div>
        </div>
        <NavLink
          to="/inspections/new"
          className="px-3 py-1.5 text-xs font-medium bg-[#315D78] rounded border border-white/15"
        >
          New Inspection
        </NavLink>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-64 max-w-[80vw] bg-[#203647] text-white flex flex-col h-full z-10">
            <div className="flex items-center justify-between px-4 h-14 border-b border-white/10">
              <span className="font-semibold text-sm">CrackSHM System</span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="p-1 rounded hover:bg-white/10"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2.5 rounded text-sm transition-colors ${
                        isActive
                          ? "bg-[#315D78] text-white font-medium"
                          : "text-slate-200 hover:bg-white/10"
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col bg-[#203647] text-white shrink-0 transition-all duration-150 sticky top-0 h-screen ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        <div className="h-14 flex items-center justify-between px-3.5 border-b border-white/10">
          {!collapsed && (
            <div className="min-w-0">
              <div className="text-sm font-semibold tracking-tight truncate">CrackSHM</div>
              <div className="text-[11px] text-slate-300 truncate">Structural Inspection</div>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="p-1.5 rounded hover:bg-white/10 text-slate-300"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2 rounded text-[13px] transition-colors ${
                    isActive
                      ? "bg-[#315D78] text-white font-medium"
                      : "text-slate-200 hover:bg-white/10"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="p-3 border-t border-white/10 text-[11px] text-slate-300 leading-relaxed">
            <div className="flex items-center gap-1.5 font-medium text-slate-200 mb-1">
              <ShieldAlert className="w-3.5 h-3.5 text-amber-300 shrink-0" />
              <span>Inspection Aid Only</span>
            </div>
            Quantitative image screening tool. Not a structural safety certification system.
          </div>
        )}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="hidden lg:flex items-center justify-between gap-3 min-h-14 px-6 bg-white border-b border-[#DCE1E7] sticky top-0 z-30">
          <div>
            <h1 className="text-base font-semibold text-[#1F2937]">{currentItem.label}</h1>
          </div>
          <div className="flex items-center gap-3 text-xs text-[#64748B]">
            <span>AI-Driven Structural Health Monitoring</span>
            <NavLink to="/inspections/new" className="btn-primary px-3 py-1.5 text-xs">
              + New Inspection
            </NavLink>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
