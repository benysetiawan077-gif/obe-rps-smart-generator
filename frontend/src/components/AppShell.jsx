import { useCallback, useEffect, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { UserButton } from "@clerk/react";
import { BadgeCheck, BookOpenCheck, Database, FilePlus2, FolderArchive, LayoutDashboard, Menu, Settings, Sparkles, UserRound } from "lucide-react";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { MeContext, ROLE_LABEL, isAdmin, useApi } from "@/lib/api";
import Registration from "@/pages/Registration";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, id: "dashboard" },
  { to: "/rps/baru", label: "Buat RPS Baru", icon: FilePlus2, id: "new-rps" },
  { to: "/rps", label: "Arsip RPS", icon: FolderArchive, id: "archive" },
  { to: "/alat-ai", label: "Alat AI Akademik", icon: Sparkles, id: "ai-tools" },
  { to: "/data-master", label: "Data Akademik", icon: Database, id: "master" },
  { to: "/profil", label: "Profil Dosen", icon: UserRound, id: "profile" },
];

const NavItems = ({ me, onClick }) => (
  <nav className="flex flex-col gap-1">
    {[...(me?.role === "pendaftar" ? [] : NAV), ...(isAdmin(me) ? [{ to: "/verifikasi", label: "Verifikasi & Institusi", icon: BadgeCheck, id: "verification" }] : []),
      ...(me?.role === "super_admin" ? [{ to: "/admin", label: "Pengaturan Sistem", icon: Settings, id: "admin" }] : [])].map((n) => (
      <NavLink key={n.to} to={n.to} end={n.to === "/" || n.to === "/rps"} onClick={onClick} data-testid={`nav-${n.id}`}
        className={({ isActive }) => `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${isActive ? "bg-[#7F0020] text-white shadow-sm" : "text-[#374151] hover:bg-[#FFF1F2] hover:text-[#7F0020]"}`}>
        <n.icon className="w-4 h-4" />{n.label}
      </NavLink>
    ))}
  </nav>
);

const AiStatus = ({ me }) => (
  <div className="rounded-lg border border-[#E5E7EB] bg-white p-3 text-xs" data-testid="ai-status-card">
    <div className="flex items-center gap-2 font-semibold text-[#1A1A1A]">
      <span className={`w-2 h-2 rounded-full ${me?.ai_ready ? "bg-green-600" : "bg-amber-500"}`} />
      {me?.ai_ready ? "Asisten AI aktif" : "Asisten AI belum tersedia"}
    </div>
    <div className="text-[#6B7280] mt-1 truncate">{isAdmin(me) ? (me?.ai_ready ? me.model : "Periksa Pengaturan Sistem") : (me?.ai_ready ? "Generator Cerdas siap digunakan" : "Coba lagi beberapa saat lagi")}</div>
  </div>
);

export default function AppShell({ children }) {
  const api = useApi();
  const [me, setMe] = useState(null);
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const reload = useCallback(() => api.get("/me").then((r) => setMe(r.data)).catch(() => {}), [api]);
  useEffect(() => { reload(); }, [reload]);
  const wide = loc.pathname.startsWith("/rps/") && loc.pathname !== "/rps/baru";

  return (
    <MeContext.Provider value={{ ...(me || {}), reload }}>
      <div className="min-h-screen flex flex-col">
        <header data-testid="app-header" className="sticky top-0 z-40 bg-[#7F0020] text-white border-b border-[#B38F24]/40 shadow-md">
          <div className="flex items-center justify-between px-4 sm:px-6 h-14">
            <div className="flex items-center gap-3">
              <Sheet open={open} onOpenChange={setOpen}>
                <SheetTrigger asChild>
                  <button className="lg:hidden p-1.5 rounded hover:bg-white/10" data-testid="mobile-menu-btn" aria-label="Menu"><Menu className="w-5 h-5" /></button>
                </SheetTrigger>
                <SheetContent side="left" className="bg-[#FAF7F2] w-72 p-4">
                  <div className="font-serif-display font-bold text-[#7F0020] mb-6 mt-2">OBE-RPS</div>
                  <NavItems me={me} onClick={() => setOpen(false)} />
                  <div className="mt-6"><AiStatus me={me} /></div>
                </SheetContent>
              </Sheet>
              <Link to="/" className="flex items-center gap-2" data-testid="brand-link">
                <span className="w-8 h-8 rounded-md bg-[#D4AF37] text-[#5B0017] grid place-items-center"><BookOpenCheck className="w-5 h-5" /></span>
                <span className="font-serif-display font-bold tracking-tight text-sm sm:text-base">OBE-RPS <span className="text-[#F3E5AB]">Smart Generator</span></span>
              </Link>
            </div>
            <div className="flex items-center gap-3">
              <span className="hidden sm:inline text-xs text-white/80" data-testid="header-user-role">{ROLE_LABEL[me?.role] || ""}</span>
              <UserButton />
            </div>
          </div>
        </header>
        <div className="flex flex-1">
          {!wide && (
            <aside className="hidden lg:flex w-64 shrink-0 flex-col gap-6 bg-[#FAF7F2] border-r border-[#E5E7EB] p-4 sticky top-14 h-[calc(100vh-3.5rem)]">
              <NavItems me={me} />
              <div className="mt-auto"><AiStatus me={me} /></div>
            </aside>
          )}
          <main className="flex-1 min-w-0">{!me ? null : me.role === "pendaftar" ? <Registration /> : children}</main>
        </div>
      </div>
    </MeContext.Provider>
  );
}
