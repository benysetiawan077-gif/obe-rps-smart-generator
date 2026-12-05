import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, Check, ChevronDown, Eye, FileDown, History, Loader2, Save, ShieldCheck, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { LEVELS, SECTION_TITLES, downloadFile, errMsg, useApi, waitJob } from "@/lib/api";
import { SectionA, SectionB, SectionC, SectionD, SectionE, SectionG, SectionH, SectionI, SectionJ, SectionK, SectionM, SectionN, SectionRefs } from "@/components/editor/sections";
import SectionExam from "@/components/editor/SectionExam";
import { GenerateAllDialog, PreviewDialog, QualitySheet, VersionsSheet } from "@/components/editor/Panels";

const EDITABLE = ["identity", "authorization", "authorization_labels", "cpl", "cpmk", "sub_cpmk", "cpl_analysis", "description", "materials", "references", "lecturers", "prerequisite_courses", "weekly_plan", "assessment_plan", "rubric", "learning_experience", "course_rules", "endorsement", "endorsement_labels", "exam_uts", "exam_uas", "show_notes", "title", "status", "graduate_profile"];
const pick = (o) => Object.fromEntries(EDITABLE.filter((k) => k in o).map((k) => [k, o[k]]));

const SECTION_VIEW = {
  A: SectionA, B: SectionB, C: SectionC, D: SectionD, E: SectionE, F: (p) => <SectionRefs {...p} letter="F" />, G: SectionG, H: SectionH,
  I: SectionI, J: SectionJ, K: SectionK, L: (p) => <SectionRefs {...p} letter="L" />, M: SectionM, N: SectionN,
  O: (p) => <SectionExam {...p} kind="uts" />, P: (p) => <SectionExam {...p} kind="uas" />,
};

const ExportMenu = ({ onExport, busy }) => (
  <DropdownMenu>
    <DropdownMenuTrigger asChild>
      <Button size="sm" className="bg-[#D4AF37] text-[#5B0017] hover:bg-[#F3E5AB]" data-testid="export-menu-btn">{busy ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <FileDown className="w-4 h-4 mr-1" />}Ekspor<ChevronDown className="w-3 h-3 ml-1" /></Button>
    </DropdownMenuTrigger>
    <DropdownMenuContent align="end" className="bg-white">
      <DropdownMenuItem onClick={() => onExport("docx")} data-testid="export-docx-btn">Microsoft Word (.docx)</DropdownMenuItem>
      <DropdownMenuItem onClick={() => onExport("pdf")} data-testid="export-pdf-btn">PDF (.pdf)</DropdownMenuItem>
      <DropdownMenuItem onClick={() => onExport("xlsx")} data-testid="export-xlsx-btn">Excel (.xlsx)</DropdownMenuItem>
    </DropdownMenuContent>
  </DropdownMenu>
);

export default function RpsEditor() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const api = useApi();
  const nav = useNavigate();
  const [rps, setRps] = useState(null);
  const [progress, setProgress] = useState(null);
  const [active, setActive] = useState("A");
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [panel, setPanel] = useState(null);
  const ref = useRef(null);
  ref.current = rps;

  const load = useCallback(async () => {
    try { const { data } = await api.get(`/rps/${id}`); setRps(data); setProgress(data.progress); setDirty(false); }
    catch (e) { toast.error(errMsg(e)); nav("/rps"); }
  }, [api, id, nav]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (params.get("autogen") === "1" && rps) { setPanel("genall"); setParams({}, { replace: true }); } }, [params, rps, setParams]);

  const update = (patch) => { setRps((r) => ({ ...r, ...patch })); setDirty(true); };

  const save = useCallback(async (snapshot = false, note = "") => {
    if (!ref.current) return;
    setSaving(true);
    try {
      const { data } = await api.put(`/rps/${id}`, { data: pick(ref.current), snapshot, note });
      setProgress(data.progress); setDirty(false);
      if (snapshot) toast.success("Versi RPS berhasil disimpan");
    } catch (e) { toast.error(`Gagal menyimpan: ${errMsg(e)}`); } finally { setSaving(false); }
  }, [api, id]);

  useEffect(() => { if (!dirty) return; const t = setTimeout(() => save(false), 2500); return () => clearTimeout(t); }, [dirty, rps, save]);

  const runSection = useCallback(async (section, opts = {}) => {
    await save(false);
    const { data: job } = await api.post(`/rps/${id}/generate`, { section, ...opts });
    await waitJob(api, job);
    const { data } = await api.get(`/rps/${id}`);
    setRps(data); setProgress(data.progress); setDirty(false);
    return data;
  }, [api, id, save]);

  const gen = async (section, opts = {}) => {
    const key = section === "question" ? `question-${opts.exam}-${opts.index}` : section;
    setBusy(key);
    try { await runSection(section, opts); toast.success(section === "quality" ? "Pemeriksaan kualitas selesai" : "Hasil Gemini AI telah diterapkan. Silakan periksa dan sunting."); }
    catch (e) { toast.error(e.message || errMsg(e)); } finally { setBusy(null); }
  };

  const exportDoc = async (fmt) => {
    setExporting(true);
    try { await save(false); await downloadFile(api, `/rps/${id}/export/${fmt}`, `RPS.${fmt}`); toast.success(`Dokumen ${fmt.toUpperCase()} berhasil diunduh`); }
    catch (e) { toast.error("Ekspor gagal. Coba lagi."); } finally { setExporting(false); }
  };

  if (!rps) return <div className="h-[70vh] grid place-items-center"><Loader2 className="w-7 h-7 animate-spin text-[#7F0020]" /></div>;
  const View = SECTION_VIEW[active];
  const lv = LEVELS[rps.identity.level] || LEVELS.S1;

  return (
    <div className="max-w-[1600px] mx-auto p-3 sm:p-6">
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3 mb-5">
        <div className="flex items-center gap-3 min-w-0">
          <Button variant="ghost" size="icon" onClick={() => nav("/rps")} data-testid="editor-back-btn"><ArrowLeft className="w-5 h-5" /></Button>
          <div className="min-w-0">
            <Input value={rps.title || ""} onChange={(e) => update({ title: e.target.value })} className="font-serif-display font-bold text-lg border-0 shadow-none px-1 h-auto bg-transparent focus-visible:ring-1" data-testid="rps-title-input" />
            <div className="flex items-center gap-2 px-1 text-xs text-[#6B7280]">
              <span className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${lv.color}`} data-testid="editor-level-badge">{lv.short}</span>
              <span>{rps.identity.course_code} · {rps.identity.study_program || "Program studi belum diisi"}</span>
              <span data-testid="save-status">{saving ? "Menyimpan…" : dirty ? "Perubahan belum tersimpan" : <span className="inline-flex items-center gap-1 text-green-700"><Check className="w-3 h-3" />Tersimpan</span>}</span>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" className="bg-gradient-to-r from-[#7F0020] to-[#9E1B32] border border-[#D4AF37]/60" onClick={() => setPanel("genall")} disabled={!!busy} data-testid="generate-all-btn"><Sparkles className="w-4 h-4 mr-1 text-[#F3E5AB]" />Susun Seluruh RPS (AI)</Button>
          <Button size="sm" variant="outline" onClick={() => save(true, "Simpan versi manual")} data-testid="save-version-btn"><Save className="w-4 h-4 mr-1" />Simpan Versi</Button>
          <Button size="sm" variant="outline" onClick={() => setPanel("quality")} data-testid="quality-check-btn"><ShieldCheck className="w-4 h-4 mr-1" />Periksa Kualitas{rps.quality ? ` (${rps.quality.score})` : ""}</Button>
          <Button size="sm" variant="outline" onClick={() => setPanel("versions")} data-testid="versions-btn"><History className="w-4 h-4 mr-1" />Riwayat</Button>
          <Button size="sm" variant="outline" onClick={async () => { await save(false); setPanel("preview"); }} data-testid="preview-a4-btn"><Eye className="w-4 h-4 mr-1" />Pratinjau</Button>
          <ExportMenu onExport={exportDoc} busy={exporting} />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <aside className="lg:col-span-3 xl:col-span-2">
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-3 lg:sticky lg:top-20 lg:max-h-[82vh] overflow-y-auto shadow-sm">
            <div className="flex items-center justify-between px-1 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-[#6B7280]">Bagian A–P</span>
              <span className="text-xs font-semibold text-[#7F0020]" data-testid="progress-count">{progress?.filled}/{progress?.total}</span>
            </div>
            <div className="flex lg:flex-col gap-1 overflow-x-auto lg:overflow-visible pb-1">
              {SECTION_TITLES.map(([k, t]) => (
                <button key={k} onClick={() => setActive(k)} data-testid={`section-nav-item-${k}`}
                  className={`shrink-0 flex items-center gap-2 text-left px-2.5 py-2 rounded-lg text-xs transition-colors ${active === k ? "bg-[#7F0020] text-white" : "hover:bg-[#FFF1F2] text-[#374151]"}`}>
                  <span className={`w-5 h-5 rounded text-[10px] font-bold grid place-items-center ${active === k ? "bg-[#D4AF37] text-[#5B0017]" : "bg-[#F4F5F7]"}`}>{k}</span>
                  <span className="hidden lg:inline flex-1 leading-tight">{t}</span>
                  <span className={`w-1.5 h-1.5 rounded-full ${progress?.sections?.[k] ? "bg-green-600" : "bg-amber-400"}`} />
                </button>
              ))}
            </div>
          </div>
        </aside>
        <section className="lg:col-span-9 xl:col-span-10 bg-white rounded-xl border border-[#E5E7EB] p-4 sm:p-7 shadow-sm min-w-0 fade-up" key={active}>
          <View rps={rps} update={update} gen={gen} busy={busy} />
        </section>
      </div>

      <PreviewDialog open={panel === "preview"} onOpenChange={(v) => setPanel(v ? "preview" : null)} rpsId={id} exportBar={<ExportMenu onExport={exportDoc} busy={exporting} />} />
      <QualitySheet open={panel === "quality"} onOpenChange={(v) => setPanel(v ? "quality" : null)} quality={rps.quality} busy={busy === "quality"} onRun={() => gen("quality")} />
      <VersionsSheet open={panel === "versions"} onOpenChange={(v) => setPanel(v ? "versions" : null)} rpsId={id} onRestored={load} />
      <GenerateAllDialog open={panel === "genall"} onOpenChange={(v) => setPanel(v ? "genall" : null)} runSection={runSection} hasCpl={rps.cpl.length > 0} />
    </div>
  );
}
