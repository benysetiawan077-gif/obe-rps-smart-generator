import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Copy, FileDown, Pencil, Search, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/editor/fields";
import { LEVELS, downloadFile, errMsg, fmtDate, useApi } from "@/lib/api";

const DuplicateDialog = ({ item, onClose, onDone }) => {
  const api = useApi();
  const [f, setF] = useState({ semester: "", academic_year: "", reset_exams: false, reset_signatures: true });
  useEffect(() => { if (item) setF({ semester: item.semester || "", academic_year: "", reset_exams: false, reset_signatures: true }); }, [item]);
  const go = async () => {
    try { const { data } = await api.post(`/rps/${item.id}/duplicate`, f); toast.success("RPS berhasil diduplikasi"); onDone(data); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={!!item} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="bg-white" data-testid="duplicate-dialog">
        <DialogHeader><DialogTitle className="font-serif-display text-[#7F0020]">Duplikasi RPS untuk semester baru</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Semester" value={f.semester} onChange={(v) => setF({ ...f, semester: v })} testid="duplicate-semester-input" />
          <Field label="Tahun Akademik baru" value={f.academic_year} onChange={(v) => setF({ ...f, academic_year: v })} placeholder="2027/2028" testid="duplicate-year-input" />
        </div>
        <label className="flex items-center gap-2 text-sm"><Checkbox checked={f.reset_exams} onCheckedChange={(v) => setF({ ...f, reset_exams: !!v })} data-testid="duplicate-reset-exams" />Kosongkan naskah soal UTS/UAS</label>
        <label className="flex items-center gap-2 text-sm"><Checkbox checked={f.reset_signatures} onCheckedChange={(v) => setF({ ...f, reset_signatures: !!v })} />Kosongkan tanggal pengesahan</label>
        <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={go} data-testid="duplicate-confirm-btn">Duplikasi</Button>
      </DialogContent>
    </Dialog>
  );
};

export default function RpsArchive() {
  const api = useApi();
  const nav = useNavigate();
  const [items, setItems] = useState([]);
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("");
  const [dup, setDup] = useState(null);
  const load = useCallback(() => api.get("/rps", { params: { q, level } }).then((r) => setItems(r.data)), [api, q, level]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  const del = async (r) => {
    if (!window.confirm(`Hapus "${r.title}"?`)) return;
    try { await api.delete(`/rps/${r.id}`); toast.success("RPS dihapus"); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const exp = async (r, fmt) => { try { await downloadFile(api, `/rps/${r.id}/export/${fmt}`, `RPS.${fmt}`); } catch { toast.error("Ekspor gagal"); } };

  return (
    <div className="p-4 sm:p-8 max-w-7xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
        <div><h1 className="font-serif-display text-3xl font-bold">Arsip RPS</h1><p className="text-sm text-[#6B7280] mt-1">Kelola seluruh RPS mata kuliah Anda.</p></div>
        <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={() => nav("/rps/baru")} data-testid="archive-new-rps-btn">Buat RPS Baru</Button>
      </div>
      <div className="flex flex-col sm:flex-row gap-3 mb-5">
        <div className="relative flex-1"><Search className="w-4 h-4 absolute left-3 top-3 text-[#6B7280]" /><Input className="pl-9 bg-white" placeholder="Cari mata kuliah, kode, atau program studi" value={q} onChange={(e) => setQ(e.target.value)} data-testid="archive-search-input" /></div>
        <div className="flex gap-1.5">{["", "S1", "S2", "S3"].map((l) => <Button key={l || "all"} size="sm" variant={level === l ? "default" : "outline"} className={level === l ? "bg-[#7F0020]" : "bg-white"} onClick={() => setLevel(l)} data-testid={`archive-filter-${l || "all"}`}>{l || "Semua"}</Button>)}</div>
      </div>
      <div className="bg-white rounded-xl border overflow-x-auto">
        <table className="w-full text-sm min-w-[760px]">
          <thead className="bg-[#F4F5F7] text-xs uppercase tracking-wide text-[#6B7280]"><tr><th className="text-left p-3">Mata Kuliah</th><th className="p-3">Jenjang</th><th className="p-3">Semester / TA</th><th className="p-3">Kelengkapan</th><th className="p-3">Kualitas</th><th className="p-3">Diperbarui</th><th className="p-3 text-right">Aksi</th></tr></thead>
          <tbody className="divide-y">
            {items.map((r) => (
              <tr key={r.id} className="hover:bg-[#FAF7F2]" data-testid="rps-table-row">
                <td className="p-3"><p className="font-medium">{r.course_name || r.title}</p><p className="text-xs text-[#6B7280]">{r.course_code} · {r.study_program}</p></td>
                <td className="p-3 text-center"><span className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${(LEVELS[r.level] || LEVELS.S1).color}`}>{r.level}</span></td>
                <td className="p-3 text-center text-xs">{r.semester || "-"} / {r.academic_year || "-"}</td>
                <td className="p-3 text-center text-xs">{r.progress.filled}/{r.progress.total}</td>
                <td className="p-3 text-center font-semibold text-[#7F0020]">{r.quality_score ?? "—"}</td>
                <td className="p-3 text-center text-xs">{fmtDate(r.updated_at)}</td>
                <td className="p-3"><div className="flex justify-end gap-1">
                  <Button size="icon" variant="ghost" onClick={() => nav(`/rps/${r.id}`)} title="Sunting" data-testid="edit-rps-btn"><Pencil className="w-4 h-4" /></Button>
                  <Button size="icon" variant="ghost" onClick={() => setDup(r)} title="Duplikasi" data-testid="duplicate-rps-btn"><Copy className="w-4 h-4" /></Button>
                  <Button size="icon" variant="ghost" onClick={() => exp(r, "docx")} title="Unduh Word" data-testid="archive-export-docx-btn"><FileDown className="w-4 h-4" /></Button>
                  <Button size="icon" variant="ghost" onClick={() => del(r)} title="Hapus" data-testid="delete-rps-btn"><Trash2 className="w-4 h-4 text-red-700" /></Button>
                </div></td>
              </tr>
            ))}
            {!items.length && <tr><td colSpan={7} className="p-10 text-center text-[#6B7280]">Tidak ada RPS ditemukan.</td></tr>}
          </tbody>
        </table>
      </div>
      <DuplicateDialog item={dup} onClose={() => setDup(null)} onDone={() => { setDup(null); load(); }} />
    </div>
  );
}
