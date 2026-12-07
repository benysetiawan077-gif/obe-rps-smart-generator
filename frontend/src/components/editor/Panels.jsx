import { useEffect, useState } from "react";
import { CheckCircle2, CircleAlert, History, Loader2, RotateCcw, ShieldCheck, XCircle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Progress } from "@/components/ui/progress";
import { errMsg, fmtDate, useApi } from "@/lib/api";

export const PreviewDialog = ({ open, onOpenChange, rpsId, exportBar }) => {
  const api = useApi();
  const [html, setHtml] = useState("");
  useEffect(() => {
    if (!open) return;
    setHtml("");
    api.get(`/rps/${rpsId}/preview`, { responseType: "text" }).then((r) => setHtml(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [open, rpsId, api]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-[1000px] w-[96vw] h-[92vh] p-0 flex flex-col bg-white" data-testid="preview-dialog">
        <DialogHeader className="px-5 py-3 border-b flex-row items-center justify-between space-y-0">
          <DialogTitle className="font-serif-display text-[#7F0020]">Pratinjau Dokumen (A4)</DialogTitle>
          <div className="pr-8">{exportBar}</div>
        </DialogHeader>
        <div className="flex-1 bg-[#e9e9ec]">
          {html ? <iframe title="Pratinjau RPS" srcDoc={html} className="w-full h-full border-0" data-testid="preview-iframe" /> : <div className="h-full grid place-items-center"><Loader2 className="w-6 h-6 animate-spin text-[#7F0020]" /></div>}
        </div>
      </DialogContent>
    </Dialog>
  );
};

const statusIcon = (s) => (s === "baik" ? <CheckCircle2 className="w-4 h-4 text-green-700" /> : s === "kritis" ? <XCircle className="w-4 h-4 text-red-700" /> : <CircleAlert className="w-4 h-4 text-amber-600" />);

export const QualitySheet = ({ open, onOpenChange, quality, onRun, busy }) => (
  <Sheet open={open} onOpenChange={onOpenChange}>
    <SheetContent className="w-full sm:max-w-xl overflow-y-auto bg-white" data-testid="quality-panel">
      <SheetHeader><SheetTitle className="font-serif-display text-[#7F0020]">Pemeriksaan Kualitas RPS</SheetTitle></SheetHeader>
      <Button className="mt-4 w-full bg-[#7F0020] hover:bg-[#5B0017]" disabled={busy} onClick={onRun} data-testid="quality-run-btn">
        {busy ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <ShieldCheck className="w-4 h-4 mr-2" />}{busy ? "Memeriksa…" : quality ? "Periksa ulang" : "Jalankan pemeriksaan"}
      </Button>
      {quality && (
        <div className="mt-6 space-y-6">
          <div className="flex items-center gap-4">
            <div className="w-20 h-20 rounded-full border-4 border-[#D4AF37] grid place-items-center font-serif-display text-2xl font-bold text-[#7F0020]" data-testid="quality-score-badge">{quality.score}</div>
            <div className="text-sm"><p>Skor aturan: <b>{quality.rule_score}</b> · Skor telaah AI: <b>{quality.ai_score}</b></p><p className="text-xs text-[#6B7280]">Diperiksa {fmtDate(quality.checked_at)}</p></div>
          </div>
          {quality.summary && <p className="text-sm leading-relaxed bg-[#FAF7F2] rounded-lg p-3" data-testid="quality-summary">{quality.summary}</p>}
          <div>
            <h4 className="font-semibold text-sm mb-2">Pemeriksaan otomatis</h4>
            <div className="space-y-1.5">{quality.rules.map((r, i) => <div key={i} className="flex gap-2 text-sm items-start">{statusIcon(r.status)}<span><b>{r.aspect}:</b> {r.finding}</span></div>)}</div>
          </div>
          <div>
            <h4 className="font-semibold text-sm mb-2">Temuan & rekomendasi AI</h4>
            <div className="space-y-3">{quality.findings.map((f, i) => (
              <div key={i} className="rounded-lg border p-3 text-sm"><div className="flex items-center gap-2 font-semibold">{statusIcon(f.status)}{f.aspect}</div><p className="mt-1 text-[#374151]">{f.finding}</p>{f.recommendation && <p className="mt-1 text-[#7F0020]">Rekomendasi: {f.recommendation}</p>}</div>
            ))}</div>
          </div>
        </div>
      )}
    </SheetContent>
  </Sheet>
);

export const VersionsSheet = ({ open, onOpenChange, rpsId, onRestored }) => {
  const api = useApi();
  const [items, setItems] = useState([]);
  useEffect(() => { if (open) api.get(`/rps/${rpsId}/versions`).then((r) => setItems(r.data)); }, [open, rpsId, api]);
  const restore = async (v) => {
    if (!window.confirm("Pulihkan versi ini? Isi saat ini akan disimpan sebagai versi baru.")) return;
    try { await api.post(`/rps/${rpsId}/versions/${v.id}/restore`); toast.success("Versi dipulihkan"); onRestored(); onOpenChange(false); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full sm:max-w-md overflow-y-auto bg-white" data-testid="versions-panel">
        <SheetHeader><SheetTitle className="font-serif-display text-[#7F0020] flex items-center gap-2"><History className="w-5 h-5" />Riwayat Perubahan</SheetTitle></SheetHeader>
        <div className="mt-4 space-y-2">
          {items.map((v) => (
            <div key={v.id} className="flex items-center justify-between rounded-lg border p-3" data-testid="version-item">
              <div><p className="text-sm font-medium">{v.note}</p><p className="text-xs text-[#6B7280]">{fmtDate(v.created_at)}</p></div>
              <Button size="sm" variant="outline" onClick={() => restore(v)} data-testid="version-restore-btn"><RotateCcw className="w-4 h-4 mr-1" />Pulihkan</Button>
            </div>
          ))}
          {!items.length && <p className="text-sm text-[#6B7280]">Belum ada riwayat. Riwayat dibuat saat simpan versi atau sebelum AI mengubah isi.</p>}
        </div>
      </SheetContent>
    </Sheet>
  );
};

export const FULL_STEPS = [
  ["cpl", "Analisis CPL"], ["cp", "CPMK & Sub-CPMK"], ["description", "Deskripsi mata kuliah"], ["materials", "Bahan kajian"],
  ["references", "Referensi"], ["weekly_plan", "Rencana pembelajaran mingguan"], ["assessment", "Rancangan penilaian"], ["rubric", "Rubrik penilaian"],
  ["learning", "Pengalaman belajar & media"], ["rules", "Ketentuan perkuliahan"], ["uts", "Naskah soal UTS"], ["uas", "Naskah soal UAS"],
];

export const GenerateAllDialog = ({ open, onOpenChange, runSection, hasCpl }) => {
  const [state, setState] = useState({});
  const [running, setRunning] = useState(false);
  const [skipCpl, setSkipCpl] = useState(hasCpl);
  useEffect(() => { if (open && !running) { setState({}); setSkipCpl(hasCpl); } }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  const steps = FULL_STEPS.filter(([k]) => !(k === "cpl" && skipCpl));
  const done = Object.values(state).filter((s) => s === "done").length;
  const start = async (from = 0) => {
    setRunning(true);
    for (const [k] of steps.slice(from)) {
      if (state[k] === "done") continue;
      setState((s) => ({ ...s, [k]: "running" }));
      try { await runSection(k, {}); setState((s) => ({ ...s, [k]: "done" })); }
      catch (e) { setState((s) => ({ ...s, [k]: "error" })); toast.error(`${k}: ${e.message}`); setRunning(false); return; }
    }
    setRunning(false);
    toast.success("Seluruh bagian RPS selesai disusun AI. Silakan periksa dan sunting.");
  };
  return (
    <Dialog open={open} onOpenChange={(v) => !running && onOpenChange(v)}>
      <DialogContent className="bg-white max-w-lg" data-testid="generate-all-dialog">
        <DialogHeader><DialogTitle className="font-serif-display text-[#7F0020]">Susun Seluruh RPS dengan Asisten AI</DialogTitle></DialogHeader>
        <p className="text-sm text-[#6B7280]">AI menyusun bagian secara bertahap sesuai jenjang. Setiap hasil langsung tersimpan; jika terjadi gangguan, lanjutkan dari bagian yang gagal.</p>
        {hasCpl && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={skipCpl} disabled={running} onChange={(e) => setSkipCpl(e.target.checked)} data-testid="skip-cpl-checkbox" />Pertahankan CPL yang sudah saya isi (lewati analisis CPL)</label>}
        <Progress value={(done / steps.length) * 100} className="h-2" />
        <div className="grid grid-cols-2 gap-1.5 text-sm">
          {steps.map(([k, l]) => (
            <div key={k} className="flex items-center gap-2" data-testid={`gen-step-${k}`}>
              {state[k] === "running" ? <Loader2 className="w-4 h-4 animate-spin text-[#B38F24]" /> : state[k] === "done" ? <CheckCircle2 className="w-4 h-4 text-green-700" /> : state[k] === "error" ? <XCircle className="w-4 h-4 text-red-700" /> : <span className="w-4 h-4 rounded-full border" />}
              {l}
            </div>
          ))}
        </div>
        <Button className="bg-[#7F0020] hover:bg-[#5B0017]" disabled={running} onClick={() => start(0)} data-testid="wizard-generate-btn">
          {running ? "Asisten AI sedang menyusun… (beberapa menit)" : done ? "Lanjutkan / ulangi yang gagal" : "Mulai susun seluruh RPS"}
        </Button>
      </DialogContent>
    </Dialog>
  );
};
