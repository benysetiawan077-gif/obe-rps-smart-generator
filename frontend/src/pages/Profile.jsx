import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/editor/fields";
import { errMsg, useApi, useMe } from "@/lib/api";

const FIELDS = [["full_name", "Nama lengkap & gelar"], ["nidn", "NIDN"], ["nip", "NIP"], ["academic_rank", "Jabatan fungsional"], ["email", "Email"], ["phone", "Telepon"],
  ["faculty", "Fakultas / UPPS"], ["study_program", "Program Studi"], ["expertise", "Bidang keahlian"]];

export default function Profile() {
  const api = useApi();
  const me = useMe();
  const [p, setP] = useState({});
  const [ready, setReady] = useState(false);
  useEffect(() => {
    if (ready || !me?.user_id) return;
    setP(me.profile ? { email: me.email, ...me.profile } : { email: me.email, full_name: me.name });
    setReady(true);
  }, [ready, me?.user_id, me?.profile, me?.email, me?.name]);
  const save = async () => {
    try { await api.put("/profile", Object.fromEntries(FIELDS.map(([k]) => [k, p[k] || ""]))); toast.success("Profil tersimpan"); me.reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="p-4 sm:p-8 max-w-4xl mx-auto">
      <h1 className="font-serif-display text-3xl font-bold">Profil Dosen</h1>
      <p className="text-sm text-[#6B7280] mt-1">Data profil dipakai otomatis sebagai pengembang RPS dan dosen pengampu.</p>
      <div className="bg-white rounded-xl border p-6 mt-6 grid sm:grid-cols-2 gap-4">
        <div className="sm:col-span-2 rounded-lg bg-[#FAF7F2] border px-4 py-3 text-sm" data-testid="profile-institution">Perguruan Tinggi: <b>{me?.profile?.institution || "-"}</b>
          <span className="block text-xs text-[#6B7280]">Identitas institusi dikelola administrator. Fakultas dan program studi dapat Anda ubah sendiri.</span></div>
        {FIELDS.map(([k, l]) => <Field key={k} label={l} value={p[k]} onChange={(v) => setP({ ...p, [k]: v })} testid={`profile-${k}`} />)}
        <div className="sm:col-span-2"><Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={save} data-testid="profile-save-btn">Simpan Profil</Button></div>
      </div>
    </div>
  );
}
