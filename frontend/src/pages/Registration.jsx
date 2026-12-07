import { useCallback, useEffect, useState } from "react";
import { Building2, Clock, Loader2, Plus, Search, XCircle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/editor/fields";
import { InstitutionForm } from "@/components/InstitutionForm";
import { errMsg, useApi, useMe } from "@/lib/api";

const EMPTY_INST = { name: "", type: "", address: "", city: "", province: "", website: "", logo_path: "" };
const PERSON = [["full_name", "Nama lengkap & gelar *"], ["phone", "Nomor HP *"], ["nidn", "NIDN / NIDK / NIP (opsional)"], ["academic_rank", "Jabatan akademik"],
  ["faculty", "Fakultas *"], ["study_program", "Program studi *"]];

const InstitutionPicker = ({ selected, onSelect }) => {
  const api = useApi();
  const [q, setQ] = useState("");
  const [items, setItems] = useState([]);
  useEffect(() => {
    const t = setTimeout(() => api.get("/institutions", { params: { q } }).then((r) => setItems(r.data)).catch(() => {}), 300);
    return () => clearTimeout(t);
  }, [q, api]);
  return (
    <div className="space-y-2">
      <div className="relative"><Search className="w-4 h-4 absolute left-3 top-2.5 text-[#6B7280]" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari nama perguruan tinggi…" className="pl-9 bg-white" data-testid="inst-search-input" /></div>
      <div className="max-h-56 overflow-auto rounded-lg border divide-y bg-white">
        {items.map((i) => (
          <button type="button" key={i.id} onClick={() => onSelect(i)} data-testid={`inst-option-${i.id}`}
            className={`w-full text-left px-3 py-2 text-sm transition-colors ${selected?.id === i.id ? "bg-[#FFF1F2] text-[#7F0020] font-semibold" : "hover:bg-[#FAF7F2]"}`}>
            {i.name}<span className="block text-xs text-[#6B7280] font-normal">{[i.type, i.city, i.province].filter(Boolean).join(" · ")}</span>
          </button>
        ))}
        {!items.length && <p className="px-3 py-4 text-xs text-[#6B7280]" data-testid="inst-empty">Perguruan tinggi tidak ditemukan. Gunakan "Ajukan Perguruan Tinggi Baru".</p>}
      </div>
    </div>
  );
};

const StatusCard = ({ data, onEdit }) => {
  const reg = data.registration || {};
  const waitingInst = reg.status === "approved" && data.institution?.status !== "approved";
  if (reg.status === "rejected") return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm" data-testid="registration-rejected">
      <p className="font-semibold text-red-800 flex items-center gap-2"><XCircle className="w-4 h-4" />Pendaftaran belum disetujui</p>
      <p className="mt-1 text-red-700" data-testid="registration-reject-reason">Alasan: {reg.reject_reason || "-"}</p>
      <p className="mt-1 text-red-700">Perbaiki data di bawah ini, lalu kirim ulang.</p>
    </div>
  );
  return (
    <div className="rounded-xl border border-[#D4AF37]/50 bg-[#FFFBEB] p-6" data-testid="registration-pending">
      <p className="font-serif-display text-xl font-bold text-[#7F0020] flex items-center gap-2"><Clock className="w-5 h-5" />MENUNGGU VERIFIKASI</p>
      <p className="text-sm mt-2 text-[#374151]">{waitingInst ? "Data Anda telah disetujui. Akun akan aktif otomatis setelah pengajuan perguruan tinggi diverifikasi administrator." : "Pendaftaran Anda sedang diperiksa administrator. Anda akan menerima email ketika akun aktif."}</p>
      <div className="mt-4 text-sm grid sm:grid-cols-2 gap-2 text-[#374151]">
        <p><b>Nama:</b> {reg.full_name}</p><p><b>Perguruan tinggi:</b> {data.institution?.name}</p>
        <p><b>Fakultas:</b> {reg.faculty}</p><p><b>Program studi:</b> {reg.study_program}</p>
      </div>
      {reg.status === "pending" && <Button variant="outline" size="sm" className="mt-4" onClick={onEdit} data-testid="registration-edit-btn">Ubah data pendaftaran</Button>}
    </div>
  );
};

export default function Registration() {
  const api = useApi();
  const me = useMe();
  const [data, setData] = useState(null);
  const [f, setF] = useState({});
  const [inst, setInst] = useState(null);
  const [newInst, setNewInst] = useState(null);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get("/registration").then(({ data: d }) => {
    setData(d);
    const r = d.registration || {};
    setF({ full_name: r.full_name || me?.name || "", phone: r.phone, nidn: r.nidn, academic_rank: r.academic_rank, faculty: r.faculty, study_program: r.study_program });
    if (d.institution?.status === "approved") setInst(d.institution);
    else if (d.institution) setNewInst({ ...EMPTY_INST, ...d.institution });
  }), [api, me?.name]);
  useEffect(() => { load(); }, [load]);

  const submit = async () => {
    setBusy(true);
    try {
      await api.post("/registration", { ...f, institution_id: newInst ? null : inst?.id, new_institution: newInst });
      toast.success("Pendaftaran terkirim. Menunggu verifikasi administrator.");
      setEditing(false); load();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!data) return <div className="h-[60vh] grid place-items-center"><Loader2 className="w-6 h-6 animate-spin text-[#7F0020]" /></div>;
  const status = data.registration?.status;
  const showForm = !status || status === "rejected" || editing;

  return (
    <div className="p-4 sm:p-8 max-w-4xl mx-auto space-y-6" data-testid="registration-page">
      <div><h1 className="font-serif-display text-3xl font-bold">Pendaftaran Dosen</h1>
        <p className="text-sm text-[#6B7280] mt-1">Lengkapi identitas dan perguruan tinggi Anda. Akun aktif setelah diverifikasi administrator. Email: <b data-testid="registration-email">{data.email}</b></p></div>
      {status && <StatusCard data={data} onEdit={() => setEditing(true)} />}
      {showForm && (<>
        <div className="bg-white rounded-xl border p-6 grid sm:grid-cols-2 gap-4">
          {PERSON.map(([k, l]) => <Field key={k} label={l} value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} testid={`reg-${k}`} />)}
        </div>
        <div className="bg-white rounded-xl border p-6 space-y-4">
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <h2 className="font-serif-display font-bold text-[#7F0020] flex items-center gap-2"><Building2 className="w-4 h-4" />Perguruan Tinggi</h2>
            <Button variant="outline" size="sm" onClick={() => setNewInst(newInst ? null : { ...EMPTY_INST })} data-testid="reg-new-inst-toggle">
              {newInst ? "Pilih dari daftar" : <><Plus className="w-4 h-4 mr-1" />Ajukan Perguruan Tinggi Baru</>}</Button>
          </div>
          {newInst ? <InstitutionForm value={newInst} onChange={setNewInst} prefix="reg-inst" /> : <InstitutionPicker selected={inst} onSelect={setInst} />}
          {!newInst && inst && <p className="text-sm" data-testid="reg-selected-inst">Dipilih: <b>{inst.name}</b></p>}
        </div>
        <div className="flex gap-2">
          <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={submit} disabled={busy} data-testid="reg-submit-btn">{busy && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}Kirim Pendaftaran</Button>
          {editing && <Button variant="ghost" onClick={() => setEditing(false)} data-testid="reg-cancel-btn">Batal</Button>}
        </div>
      </>)}
    </div>
  );
}
