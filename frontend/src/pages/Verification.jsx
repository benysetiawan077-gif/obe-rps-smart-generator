import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { Check, GitMerge, Pencil, Plus, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { InstStatus, InstitutionForm } from "@/components/InstitutionForm";
import { errMsg, isAdmin, useApi, useMe } from "@/lib/api";

const StatusFilter = ({ value, onChange, options, testid }) => (
  <Select value={value} onValueChange={onChange}><SelectTrigger className="w-48 bg-white" data-testid={testid}><SelectValue /></SelectTrigger>
    <SelectContent>{options.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent></Select>
);

const RejectDialog = ({ target, onClose, onSubmit }) => {
  const [reason, setReason] = useState("");
  useEffect(() => setReason(""), [target]);
  return (
    <Dialog open={!!target} onOpenChange={(o) => !o && onClose()}>
      <DialogContent><DialogHeader><DialogTitle className="text-[#7F0020]">Tolak: {target?.label}</DialogTitle></DialogHeader>
        <Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Tuliskan alasan penolakan" rows={4} data-testid="reject-reason-input" />
        <Button className="bg-red-700 hover:bg-red-800" onClick={() => onSubmit(reason)} data-testid="reject-confirm-btn">Tolak & kirim alasan</Button>
      </DialogContent>
    </Dialog>
  );
};

const RegRow = ({ r, onApprove, onReject }) => {
  const g = r.registration;
  return (
    <div className="py-4 grid md:grid-cols-[1fr_auto] gap-3" data-testid={`reg-row-${r.user_id}`}>
      <div className="text-sm space-y-0.5">
        <p className="font-semibold">{g.full_name} <span className="text-xs font-normal text-[#6B7280]">· {r.email}</span></p>
        <p className="text-[#374151]">{[g.academic_rank, g.nidn && `NIDN/NIDK/NIP ${g.nidn}`, g.phone].filter(Boolean).join(" · ")}</p>
        <p className="text-[#374151]">{g.faculty} · {g.study_program}</p>
        <p className="flex items-center gap-2 flex-wrap">{r.institution?.name || "-"} <InstStatus status={r.institution?.status} />{g.new_institution && <span className="text-[11px] text-[#7F0020] font-semibold">pengajuan baru</span>}</p>
        {g.reject_reason && <p className="text-xs text-red-700">Alasan penolakan: {g.reject_reason}</p>}
      </div>
      {g.status !== "rejected" && r.role === "pendaftar" && (
        <div className="flex gap-2 items-start">
          {g.status === "pending" && <Button size="sm" className="bg-green-700 hover:bg-green-800" onClick={() => onApprove(r)} data-testid={`reg-approve-${r.user_id}`}><Check className="w-4 h-4 mr-1" />Setujui</Button>}
          <Button size="sm" variant="outline" className="text-red-700" onClick={() => onReject(r)} data-testid={`reg-reject-${r.user_id}`}><X className="w-4 h-4 mr-1" />Tolak</Button>
        </div>
      )}
    </div>
  );
};

const Registrants = () => {
  const api = useApi();
  const [status, setStatus] = useState("pending");
  const [items, setItems] = useState([]);
  const [rej, setRej] = useState(null);
  const load = useCallback(() => api.get("/admin/registrations", { params: { status } }).then((r) => setItems(r.data)), [api, status]);
  useEffect(() => { load(); }, [load]);
  const act = async (fn, msg) => { try { const { data } = await fn(); toast.success(typeof msg === "function" ? msg(data) : msg); setRej(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="bg-white rounded-xl border p-5">
      <StatusFilter value={status} onChange={setStatus} testid="reg-status-filter" options={[["pending", "Menunggu verifikasi"], ["approved", "Disetujui"], ["rejected", "Ditolak"]]} />
      <div className="divide-y mt-2">{items.map((r) => <RegRow key={r.user_id} r={r} onReject={(x) => setRej({ id: x.user_id, label: x.registration.full_name })}
        onApprove={(x) => act(() => api.post(`/admin/registrations/${x.user_id}/approve`), (d) => d.activated ? "Akun dosen aktif" : "Disetujui — menunggu verifikasi institusi")} />)}
        {!items.length && <p className="py-8 text-center text-sm text-[#6B7280]" data-testid="reg-empty">Tidak ada data.</p>}</div>
      <RejectDialog target={rej} onClose={() => setRej(null)} onSubmit={(reason) => act(() => api.post(`/admin/registrations/${rej.id}/reject`, { reason }), "Pendaftaran ditolak")} />
    </div>
  );
};

const MergeDialog = ({ source, onClose, onDone }) => {
  const api = useApi();
  const [list, setList] = useState([]);
  const [target, setTarget] = useState("");
  useEffect(() => { if (source) api.get("/admin/institutions", { params: { status: "approved" } }).then((r) => setList(r.data.filter((i) => i.id !== source.id))); setTarget(""); }, [source, api]);
  const go = async () => { try { await api.post(`/admin/institutions/${source.id}/merge`, { target_id: target }); toast.success("Institusi digabungkan"); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Dialog open={!!source} onOpenChange={(o) => !o && onClose()}>
      <DialogContent><DialogHeader><DialogTitle className="text-[#7F0020]">Gabungkan "{source?.name}" ke…</DialogTitle></DialogHeader>
        <p className="text-xs text-[#6B7280]">Dosen yang terhubung dipindahkan ke institusi tujuan. Dokumen RPS lama tidak berubah.</p>
        <Select value={target} onValueChange={setTarget}><SelectTrigger className="bg-white" data-testid="merge-target-select"><SelectValue placeholder="Pilih institusi tujuan" /></SelectTrigger>
          <SelectContent>{list.map((i) => <SelectItem key={i.id} value={i.id}>{i.name}</SelectItem>)}</SelectContent></Select>
        <Button className="bg-[#7F0020]" disabled={!target} onClick={go} data-testid="merge-confirm-btn">Gabungkan</Button>
      </DialogContent>
    </Dialog>
  );
};

const EditDialog = ({ inst, onClose, onDone }) => {
  const api = useApi();
  const [v, setV] = useState(null);
  useEffect(() => setV(inst), [inst]);
  const save = async () => {
    try { inst.id ? await api.put(`/admin/institutions/${inst.id}`, v) : await api.post("/admin/institutions", v); toast.success("Institusi tersimpan"); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={!!inst} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-auto"><DialogHeader><DialogTitle className="text-[#7F0020]">{inst?.id ? "Edit Identitas Institusi" : "Tambah Institusi"}</DialogTitle></DialogHeader>
        {v && <InstitutionForm value={v} onChange={setV} prefix="admin-inst" />}
        <p className="text-xs text-[#6B7280]">Perubahan hanya berlaku untuk dokumen RPS baru.</p>
        <Button className="bg-[#7F0020]" onClick={save} data-testid="inst-save-btn">Simpan</Button>
      </DialogContent>
    </Dialog>
  );
};

const InstRow = ({ i, onApprove, onReject, onEdit, onMerge }) => (
  <div className="py-4 grid md:grid-cols-[1fr_auto] gap-3" data-testid={`inst-row-${i.id}`}>
    <div className="text-sm space-y-0.5">
      <p className="font-semibold flex items-center gap-2 flex-wrap">{i.name} <InstStatus status={i.status} /></p>
      <p className="text-[#374151]">{[i.type, i.city, i.province, `${i.lecturers} dosen aktif`, i.registrants ? `${i.registrants} pendaftar menunggu` : ""].filter(Boolean).join(" · ")}</p>
      <p className="text-xs text-[#6B7280]">{[i.address, i.website].filter(Boolean).join(" · ")}</p>
      {i.reject_reason && <p className="text-xs text-red-700">Alasan penolakan: {i.reject_reason}</p>}
    </div>
    <div className="flex gap-2 items-start flex-wrap">
      {i.status === "pending" && <Button size="sm" className="bg-green-700 hover:bg-green-800" onClick={() => onApprove(i)} data-testid={`inst-approve-${i.id}`}><Check className="w-4 h-4 mr-1" />Setujui</Button>}
      {i.status === "pending" && <Button size="sm" variant="outline" className="text-red-700" onClick={() => onReject(i)} data-testid={`inst-reject-${i.id}`}><X className="w-4 h-4 mr-1" />Tolak</Button>}
      <Button size="sm" variant="outline" onClick={() => onEdit(i)} data-testid={`inst-edit-${i.id}`}><Pencil className="w-4 h-4 mr-1" />Edit</Button>
      <Button size="sm" variant="outline" onClick={() => onMerge(i)} data-testid={`inst-merge-${i.id}`}><GitMerge className="w-4 h-4 mr-1" />Gabungkan</Button>
    </div>
  </div>
);

const Institutions = () => {
  const api = useApi();
  const [status, setStatus] = useState("pending");
  const [items, setItems] = useState([]);
  const [rej, setRej] = useState(null);
  const [edit, setEdit] = useState(null);
  const [merge, setMerge] = useState(null);
  const load = useCallback(() => api.get("/admin/institutions", { params: { status: status === "all" ? "" : status } }).then((r) => setItems(r.data)), [api, status]);
  useEffect(() => { load(); }, [load]);
  const done = () => { setRej(null); setEdit(null); setMerge(null); load(); };
  const approve = async (i) => { try { const { data } = await api.post(`/admin/institutions/${i.id}/approve`); toast.success(`Institusi disetujui · ${data.activated} akun aktif`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const reject = async (reason) => { try { await api.post(`/admin/institutions/${rej.id}/reject`, { reason }); toast.success("Pengajuan institusi ditolak"); done(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="bg-white rounded-xl border p-5">
      <div className="flex justify-between gap-2 flex-wrap">
        <StatusFilter value={status} onChange={setStatus} testid="inst-status-filter" options={[["pending", "Menunggu verifikasi"], ["approved", "Disetujui"], ["rejected", "Ditolak"], ["all", "Semua"]]} />
        <Button size="sm" variant="outline" onClick={() => setEdit({ name: "", type: "", address: "", city: "", province: "", website: "", logo_path: "" })} data-testid="inst-add-btn"><Plus className="w-4 h-4 mr-1" />Tambah institusi</Button>
      </div>
      <div className="divide-y mt-2">{items.map((i) => <InstRow key={i.id} i={i} onApprove={approve} onReject={(x) => setRej({ id: x.id, label: x.name })} onEdit={setEdit} onMerge={setMerge} />)}
        {!items.length && <p className="py-8 text-center text-sm text-[#6B7280]" data-testid="inst-list-empty">Tidak ada data.</p>}</div>
      <RejectDialog target={rej} onClose={() => setRej(null)} onSubmit={reject} />
      <EditDialog inst={edit} onClose={() => setEdit(null)} onDone={done} />
      <MergeDialog source={merge} onClose={() => setMerge(null)} onDone={done} />
    </div>
  );
};

export default function Verification() {
  const me = useMe();
  if (me?.role && !isAdmin(me)) return <Navigate to="/" replace />;
  return (
    <div className="p-4 sm:p-8 max-w-5xl mx-auto space-y-6" data-testid="verification-page">
      <div><h1 className="font-serif-display text-3xl font-bold">Verifikasi & Institusi</h1>
        <p className="text-sm text-[#6B7280] mt-1">Periksa pendaftar dosen dan pengajuan perguruan tinggi. Akun aktif otomatis setelah dosen dan institusinya disetujui.</p></div>
      <Tabs defaultValue="reg">
        <TabsList><TabsTrigger value="reg" data-testid="tab-registrants">Pendaftar Dosen</TabsTrigger><TabsTrigger value="inst" data-testid="tab-institutions">Database Institusi</TabsTrigger></TabsList>
        <TabsContent value="reg"><Registrants /></TabsContent>
        <TabsContent value="inst"><Institutions /></TabsContent>
      </Tabs>
    </div>
  );
}
