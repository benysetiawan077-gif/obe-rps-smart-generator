import { useCallback, useEffect, useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Field } from "@/components/editor/fields";
import { LogoField } from "@/components/editor/sections";
import { errMsg, useApi } from "@/lib/api";

const KINDS = {
  institutions: { label: "Perguruan Tinggi & Prodi", title: (d) => `${d.study_program || "-"} — ${d.institution || ""}`, sub: (d) => `${d.faculty || ""} · ${d.level || ""} · ${d.curriculum || ""}`,
    fields: [["institution", "Perguruan Tinggi"], ["faculty", "Fakultas / UPPS"], ["study_program", "Program Studi"], ["level", "Jenjang", "level"], ["curriculum", "Kurikulum"], ["document_code", "Kode Dokumen"], ["logo_path", "Logo", "logo"],
      ["kaprodi_name", "Nama Koordinator Program Studi"], ["kaprodi_id", "NIP/NIDN Koordinator Prodi"], ["qa_name", "Nama Koordinator TPPM / Tim Mutu"], ["qa_id", "NIP/NIDN Tim Mutu"], ["dean_name", "Nama Dekan / Direktur"], ["dean_id", "NIP/NIDN Dekan / Direktur"]] },
  graduate_profiles: { label: "Profil Lulusan", title: (d) => `${d.code || ""} ${d.name || ""}`, sub: (d) => d.description, fields: [["code", "Kode (PL-1)"], ["name", "Nama Profil"], ["description", "Deskripsi", "textarea"], ["study_program", "Program Studi"]] },
  cpl: { label: "Bank CPL", title: (d) => d.code, sub: (d) => d.description, fields: [["code", "Kode CPL"], ["aspect", "Aspek (Sikap/Pengetahuan/Keterampilan Umum/Khusus)"], ["description", "Rumusan CPL", "textarea"], ["study_program", "Program Studi"], ["graduate_profile", "Profil Lulusan terkait"]] },
  courses: { label: "Mata Kuliah", title: (d) => `${d.course_code || ""} ${d.course_name || ""}`, sub: (d) => `${d.sks_t || 0} SKS T / ${d.sks_p || 0} SKS P · Semester ${d.semester || "-"} · CPL: ${d.cpl_codes || "-"}`,
    fields: [["course_name", "Nama Mata Kuliah"], ["course_code", "Kode MK"], ["course_group", "Rumpun MK"], ["sks_t", "SKS Teori"], ["sks_p", "SKS Praktik"], ["semester", "Semester"], ["cpl_codes", "Kode CPL yang dibebankan (pisahkan koma)"], ["prerequisites", "Mata kuliah prasyarat", "textarea"], ["description", "Deskripsi", "textarea"]] },
  lecturers: { label: "Dosen Pengampu", title: (d) => d.name, sub: (d) => `${d.nidn || ""} · ${d.expertise || ""}`, fields: [["name", "Nama & Gelar"], ["nidn", "NIDN / NIP"], ["expertise", "Bidang Keahlian"], ["email", "Email"]] },
  references: { label: "Referensi", title: (d) => d.citation, sub: (d) => `${d.type || ""} ${d.note ? "· " + d.note : ""}`, fields: [["citation", "Sitasi (APA)", "textarea"], ["type", "Jenis (Utama/Pendukung)"], ["topic", "Mata kuliah / topik"], ["note", "Catatan verifikasi"]] },
  academic_years: { label: "Tahun Akademik", title: (d) => d.academic_year, sub: (d) => `${d.semester_label || ""} ${d.note || ""}`, fields: [["academic_year", "Tahun Akademik (2026/2027)"], ["semester_label", "Semester (Ganjil/Genap)"], ["note", "Catatan"]] },
};

const ItemForm = ({ kind, item, onClose, onSaved }) => {
  const api = useApi();
  const [d, setD] = useState({});
  useEffect(() => setD(item?.data || {}), [item]);
  const save = async () => {
    try {
      if (item?.id) await api.put(`/master/${kind}/${item.id}`, { data: d }); else await api.post(`/master/${kind}`, { data: d });
      toast.success("Data tersimpan"); onSaved();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={!!item} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="bg-white max-w-2xl max-h-[90vh] overflow-y-auto" data-testid="master-form-dialog">
        <DialogHeader><DialogTitle className="font-serif-display text-[#7F0020]">{item?.id ? "Ubah" : "Tambah"} {KINDS[kind].label}</DialogTitle></DialogHeader>
        <div className="grid sm:grid-cols-2 gap-4">
          {KINDS[kind].fields.map(([k, l, t]) => (
            <div key={k} className={t === "textarea" || t === "logo" ? "sm:col-span-2" : ""}>
              {t === "logo" ? <LogoField path={d[k]} onChange={(v) => setD({ ...d, [k]: v })} /> : t === "level" ? (
                <div className="space-y-1.5"><Label className="text-xs font-semibold">{l}</Label>
                  <Select value={d[k] || ""} onValueChange={(v) => setD({ ...d, [k]: v })}><SelectTrigger className="bg-white" data-testid={`master-field-${k}`}><SelectValue placeholder="Pilih jenjang" /></SelectTrigger>
                    <SelectContent>{["S1", "S2", "S3"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select></div>
              ) : <Field label={l} textarea={t === "textarea"} value={d[k]} onChange={(v) => setD({ ...d, [k]: v })} testid={`master-field-${k}`} />}
            </div>
          ))}
        </div>
        <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={save} data-testid="master-save-btn">Simpan</Button>
      </DialogContent>
    </Dialog>
  );
};

export default function MasterData() {
  const api = useApi();
  const [kind, setKind] = useState("institutions");
  const [items, setItems] = useState([]);
  const [edit, setEdit] = useState(null);
  const load = useCallback(() => api.get(`/master/${kind}`).then((r) => setItems(r.data)), [api, kind]);
  useEffect(() => { load(); }, [load]);
  const del = async (it) => { if (!window.confirm("Hapus data ini?")) return; await api.delete(`/master/${kind}/${it.id}`); toast.success("Data dihapus"); load(); };
  const K = KINDS[kind];
  return (
    <div className="p-4 sm:p-8 max-w-6xl mx-auto">
      <h1 className="font-serif-display text-3xl font-bold">Data Akademik</h1>
      <p className="text-sm text-[#6B7280] mt-1">Simpan data sekali, gunakan kembali saat menyusun RPS berikutnya.</p>
      <Tabs value={kind} onValueChange={setKind} className="mt-6">
        <TabsList className="flex flex-wrap h-auto bg-white border">
          {Object.entries(KINDS).map(([k, v]) => <TabsTrigger key={k} value={k} data-testid={`master-tab-${k}`} className="data-[state=active]:bg-[#7F0020] data-[state=active]:text-white">{v.label}</TabsTrigger>)}
        </TabsList>
      </Tabs>
      <div className="flex justify-end mt-5"><Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={() => setEdit({ data: {} })} data-testid="master-add-btn"><Plus className="w-4 h-4 mr-1" />Tambah {K.label}</Button></div>
      <div className="grid md:grid-cols-2 gap-4 mt-4">
        {items.map((it) => (
          <div key={it.id} className="bg-white rounded-xl border p-4 flex justify-between gap-3 hover:border-[#D4AF37] transition-colors" data-testid="master-item">
            <div className="min-w-0"><p className="font-semibold truncate">{K.title(it.data) || "-"}</p><p className="text-xs text-[#6B7280] mt-1 line-clamp-2">{K.sub(it.data)}</p></div>
            <div className="flex gap-1 shrink-0">
              <Button size="icon" variant="ghost" onClick={() => setEdit(it)} data-testid="master-edit-btn"><Pencil className="w-4 h-4" /></Button>
              <Button size="icon" variant="ghost" onClick={() => del(it)} data-testid="master-delete-btn"><Trash2 className="w-4 h-4 text-red-700" /></Button>
            </div>
          </div>
        ))}
        {!items.length && <p className="text-sm text-[#6B7280] md:col-span-2 text-center py-10">Belum ada data {K.label.toLowerCase()}.</p>}
      </div>
      <ItemForm kind={kind} item={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} />
    </div>
  );
}
