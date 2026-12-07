import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, FilePlus2, FileText, GraduationCap, Layers3, ShieldCheck, Sparkles } from "lucide-react";
import { useUser } from "@clerk/react";
import { Button } from "@/components/ui/button";
import { LEVELS, fmtDate, useApi, useMe } from "@/lib/api";

const Stat = ({ icon: Icon, label, value, testid }) => (
  <div className="bg-white rounded-xl border border-[#E5E7EB] p-5 hover:border-[#D4AF37] transition-colors" data-testid={testid}>
    <div className="flex items-center justify-between"><span className="text-xs uppercase tracking-wide text-[#6B7280]">{label}</span><Icon className="w-4 h-4 text-[#7F0020]" /></div>
    <div className="font-serif-display text-3xl font-bold mt-3 text-[#1A1A1A]">{value ?? "—"}</div>
  </div>
);

export default function Dashboard() {
  const api = useApi();
  const me = useMe();
  const { user } = useUser();
  const nav = useNavigate();
  const [s, setS] = useState(null);
  useEffect(() => { api.get("/stats").then((r) => setS(r.data)).catch(() => {}); }, [api]);
  const name = me?.profile?.full_name || user?.fullName || "Bapak/Ibu Dosen";

  return (
    <div className="p-4 sm:p-8 max-w-7xl mx-auto space-y-8">
      <div className="relative grain overflow-hidden rounded-2xl bg-[#7F0020] text-white p-6 sm:p-10 fade-up">
        <div className="relative grid lg:grid-cols-12 gap-6 items-end">
          <div className="lg:col-span-8">
            <p className="text-xs uppercase tracking-[0.2em] text-[#F3E5AB]">Ruang kerja dosen</p>
            <h1 className="font-serif-display text-3xl sm:text-4xl lg:text-5xl font-bold mt-3 leading-tight" data-testid="dashboard-greeting">Selamat datang, {name}</h1>
            <p className="mt-3 text-white/80 max-w-xl text-sm sm:text-base">Susun RPS berbasis OBE lengkap A–P, termasuk rubrik dan naskah soal UTS/UAS, dengan bantuan Asisten AI.</p>
          </div>
          <div className="lg:col-span-4 flex flex-wrap gap-3 lg:justify-end">
            <Button onClick={() => nav("/rps/baru")} className="bg-[#D4AF37] text-[#5B0017] hover:bg-[#F3E5AB] rounded-full px-6" data-testid="create-rps-modal-trigger"><FilePlus2 className="w-4 h-4 mr-2" />Buat RPS Baru</Button>
            <Button onClick={() => nav("/alat-ai")} variant="outline" className="rounded-full border-white/40 bg-transparent text-white hover:bg-white/10 hover:text-white" data-testid="explore-ai-tools-btn"><Sparkles className="w-4 h-4 mr-2" />Alat AI</Button>
          </div>
        </div>
      </div>

      {me && !me.ai_ready && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="ai-not-ready-alert">
          Asisten AI belum tersedia. {me.role === "super_admin" ? <Link to="/admin" className="underline font-semibold">Periksa Pengaturan Sistem</Link> : "Silakan coba lagi beberapa saat lagi atau hubungi administrator."} Penyusunan manual tetap dapat dilakukan.
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4" data-testid="dashboard-stats-container">
        <Stat icon={FileText} label="Total RPS" value={s?.total} testid="stat-total" />
        <Stat icon={Layers3} label="RPS Lengkap" value={s?.complete} testid="stat-complete" />
        <Stat icon={ShieldCheck} label="Rata-rata Skor Kualitas" value={s?.avg_quality ?? "—"} testid="stat-quality" />
        <Stat icon={Sparkles} label="Generasi AI" value={s?.ai_generations} testid="stat-ai" />
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-white rounded-xl border border-[#E5E7EB] overflow-hidden">
          <div className="flex items-center justify-between p-5 border-b">
            <h2 className="font-serif-display font-bold text-[#7F0020]">RPS Terkini</h2>
            <Link to="/rps" className="text-sm text-[#7F0020] inline-flex items-center gap-1 hover:underline" data-testid="view-all-rps-link">Lihat arsip <ArrowRight className="w-4 h-4" /></Link>
          </div>
          <div className="divide-y">
            {s?.recent?.map((r) => (
              <button key={r.id} onClick={() => nav(`/rps/${r.id}`)} className="w-full text-left p-4 hover:bg-[#FAF7F2] flex items-center gap-4 transition-colors" data-testid="rps-table-row">
                <span className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${(LEVELS[r.level] || LEVELS.S1).color}`}>{r.level}</span>
                <div className="flex-1 min-w-0"><p className="font-medium truncate">{r.course_name || r.title}</p><p className="text-xs text-[#6B7280]">{r.course_code} · {r.academic_year || "-"} · diperbarui {fmtDate(r.updated_at)}</p></div>
                <div className="w-24 hidden sm:block"><div className="h-1.5 bg-[#F4F5F7] rounded"><div className="h-full rounded bg-[#D4AF37]" style={{ width: `${(r.progress.filled / r.progress.total) * 100}%` }} /></div><p className="text-[10px] text-[#6B7280] mt-1">{r.progress.filled}/{r.progress.total} bagian</p></div>
              </button>
            ))}
            {s && !s.recent.length && (
              <div className="p-10 text-center"><p className="text-sm text-[#6B7280]">Belum ada RPS. Mulai susun RPS pertama Anda.</p><Button className="mt-4 bg-[#7F0020]" onClick={() => nav("/rps/baru")} data-testid="empty-create-rps-btn">Buat RPS</Button></div>
            )}
          </div>
        </div>
        <div className="lg:col-span-4 space-y-6">
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-5">
            <h2 className="font-serif-display font-bold text-[#7F0020] mb-4 flex items-center gap-2"><GraduationCap className="w-5 h-5" />Sebaran Jenjang</h2>
            {Object.entries(LEVELS).map(([k, v]) => (
              <div key={k} className="flex items-center gap-3 mb-3"><span className="w-28 text-sm">{v.label}</span><div className="flex-1 h-2 bg-[#F4F5F7] rounded"><div className="h-full rounded bg-[#7F0020]" style={{ width: `${s?.total ? ((s.by_level[k] || 0) / s.total) * 100 : 0}%` }} /></div><span className="text-sm font-semibold w-6 text-right" data-testid={`level-count-${k}`}>{s?.by_level?.[k] ?? 0}</span></div>
            ))}
          </div>
          <div className="bg-[#FAF7F2] rounded-xl border border-[#E5E7EB] p-5 text-sm space-y-2">
            <h2 className="font-serif-display font-bold text-[#7F0020]">Alur OBE</h2>
            <p className="text-[#374151] leading-relaxed">Profil Lulusan → CPL → Mata Kuliah → CPMK → Sub-CPMK → Aktivitas Pembelajaran → Penilaian.</p>
            <Link to="/data-master" className="text-[#7F0020] font-semibold hover:underline inline-flex items-center gap-1" data-testid="manage-master-link">Kelola data akademik <ArrowRight className="w-4 h-4" /></Link>
          </div>
        </div>
      </div>
    </div>
  );
}
