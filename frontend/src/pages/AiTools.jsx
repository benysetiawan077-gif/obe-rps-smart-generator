import { useCallback, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { BookText, ClipboardList, Copy, FileQuestion, Loader2, MessagesSquare, Network, Sparkles, Table2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Field } from "@/components/editor/fields";
import { LEVELS, errMsg, fmtDate, useApi, waitJob } from "@/lib/api";

const TOOLS = [
  ["bahan_ajar", "Generator Bahan Ajar", BookText], ["diskusi", "Pertanyaan Diskusi", MessagesSquare], ["studi_kasus", "Studi Kasus", ClipboardList],
  ["soal", "Soal Evaluasi", FileQuestion], ["rubrik", "Rubrik Penilaian", Table2], ["analisis_cpl", "Analisis CPL → CPMK", Network],
];

export default function AiTools() {
  const api = useApi();
  const [tool, setTool] = useState("bahan_ajar");
  const [f, setF] = useState({ topic: "", level: "S1", context: "" });
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const loadHist = useCallback(() => api.get("/ai/history", { params: { kind: "tool" } }).then((r) => setHistory(r.data.filter((h) => h.result))), [api]);
  useEffect(() => { loadHist(); }, [loadHist]);

  const run = async () => {
    if (!f.topic.trim()) return toast.error("Topik wajib diisi");
    setBusy(true); setResult(null);
    try {
      const { data: job } = await api.post("/ai/tools", { tool, ...f });
      const done = await waitJob(api, job);
      setResult(done.result); loadHist(); toast.success("Hasil AI siap diperiksa");
    } catch (e) { toast.error(e.message || errMsg(e)); } finally { setBusy(false); }
  };

  return (
    <div className="p-4 sm:p-8 max-w-7xl mx-auto">
      <h1 className="font-serif-display text-3xl font-bold">Alat AI Akademik</h1>
      <p className="text-sm text-[#6B7280] mt-1">Kembangkan perangkat pembelajaran pendukung dengan Asisten AI. Hasil tersimpan otomatis di riwayat.</p>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mt-6">
        {TOOLS.map(([k, l, I]) => (
          <button key={k} onClick={() => setTool(k)} data-testid={`ai-tool-${k}`} className={`rounded-xl border-2 p-4 text-left transition-colors ${tool === k ? "border-[#7F0020] bg-[#FFF1F2]" : "bg-white border-[#E5E7EB] hover:border-[#D4AF37]"}`}>
            <I className="w-5 h-5 text-[#7F0020]" /><p className="text-sm font-semibold mt-2">{l}</p>
          </button>
        ))}
      </div>
      <div className="grid lg:grid-cols-12 gap-6 mt-6">
        <div className="lg:col-span-4 bg-white rounded-xl border p-5 space-y-4 h-fit">
          <Field label="Topik / Mata Kuliah" value={f.topic} onChange={(v) => setF({ ...f, topic: v })} placeholder="Mis. Analisis Laporan Keuangan — Rasio Likuiditas" testid="ai-tool-topic-input" />
          <div className="space-y-1.5"><Label className="text-xs font-semibold">Jenjang</Label>
            <Select value={f.level} onValueChange={(v) => setF({ ...f, level: v })}><SelectTrigger className="bg-white" data-testid="ai-tool-level-select"><SelectValue /></SelectTrigger>
              <SelectContent>{Object.entries(LEVELS).map(([k, v]) => <SelectItem key={k} value={k}>{v.label}</SelectItem>)}</SelectContent></Select></div>
          <Field label="Konteks tambahan (CPMK, jumlah, karakter kelas)" textarea rows={5} value={f.context} onChange={(v) => setF({ ...f, context: v })} testid="ai-tool-context-input" />
          <Button className={`w-full bg-gradient-to-r from-[#7F0020] to-[#9E1B32] ${busy ? "ai-pulse" : ""}`} disabled={busy} onClick={run} data-testid="ai-tool-run-btn">
            {busy ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Sparkles className="w-4 h-4 mr-2 text-[#F3E5AB]" />}{busy ? "Asisten AI sedang menyusun…" : "Hasilkan"}
          </Button>
        </div>
        <div className="lg:col-span-8 bg-white rounded-xl border p-5 sm:p-7 min-h-[300px]" data-testid="ai-tool-result">
          {result ? (
            <>
              <div className="flex justify-between items-start gap-3 mb-3">
                <h2 className="font-serif-display text-xl font-bold text-[#7F0020]">{result.title}</h2>
                <Button size="sm" variant="outline" onClick={() => { navigator.clipboard.writeText(result.content); toast.success("Disalin"); }} data-testid="ai-tool-copy-btn"><Copy className="w-4 h-4 mr-1" />Salin</Button>
              </div>
              <div className="md text-sm text-[#374151]"><ReactMarkdown>{result.content}</ReactMarkdown></div>
            </>
          ) : <div className="h-full grid place-items-center text-sm text-[#6B7280] text-center">{busy ? "Asisten AI sedang menganalisis kebutuhan dan menyusun materi…" : "Pilih alat, isi topik, lalu klik Hasilkan."}</div>}
        </div>
      </div>
      <h2 className="font-serif-display text-lg font-bold mt-10 mb-3">Riwayat Hasil AI</h2>
      <div className="grid md:grid-cols-2 gap-3">
        {history.map((h) => (
          <button key={h.id} onClick={() => setResult(h.result)} className="text-left bg-white rounded-lg border p-3 hover:border-[#D4AF37]" data-testid="ai-history-item">
            <p className="text-sm font-semibold truncate">{h.result?.title || h.topic}</p>
            <p className="text-xs text-[#6B7280]">{TOOLS.find((t) => t[0] === h.tool)?.[1]} · {fmtDate(h.created_at)}</p>
          </button>
        ))}
        {!history.length && <p className="text-sm text-[#6B7280]">Belum ada riwayat.</p>}
      </div>
    </div>
  );
}
