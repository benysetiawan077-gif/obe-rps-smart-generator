import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, ChevronLeft, ChevronRight, Sparkles, SquarePen } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { EditableTable, Field } from "@/components/editor/fields";
import { IdentityForm } from "@/components/editor/sections";
import { LEVELS, errMsg, useApi, useMe } from "@/lib/api";

const STEPS = ["Identitas", "Jenjang", "CPL & Pertemuan", "Mulai"];

const Picker = ({ label, items, title, onPick, testid }) => (
  <div className="space-y-1.5">
    <Label className="text-xs font-semibold">{label}</Label>
    <Select onValueChange={(v) => onPick(items.find((x) => x.id === v))}>
      <SelectTrigger className="bg-white" data-testid={testid}><SelectValue placeholder={items.length ? "Pilih dari data tersimpan" : "Belum ada data tersimpan"} /></SelectTrigger>
      <SelectContent>{items.map((x) => <SelectItem key={x.id} value={x.id}>{title(x.data)}</SelectItem>)}</SelectContent>
    </Select>
  </div>
);

export default function NewRps() {
  const api = useApi();
  const me = useMe();
  const nav = useNavigate();
  const [step, setStep] = useState(0);
  const [m, setM] = useState({ institutions: [], courses: [], cpl: [], graduate_profiles: [] });
  const [identity, setIdentity] = useState({ level: "S1", sks_t: 2, sks_p: 0, course_group: "Wajib", language: "Indonesia", mode: "Luring" });
  const [extra, setExtra] = useState({ lecturer_input: "", prerequisite_text: "" });
  const [sign, setSign] = useState({});
  const [cpl, setCpl] = useState([]);
  const [weeks, setWeeks] = useState(16);
  const [gp, setGp] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    Promise.all(["institutions", "courses", "cpl", "graduate_profiles"].map((k) => api.get(`/master/${k}`).then((r) => [k, r.data]))).then((e) => setM(Object.fromEntries(e))).catch(() => {});
  }, [api]);
  useEffect(() => {
    const p = me?.profile;
    if (p) {
      setIdentity((i) => ({ institution: p.institution, faculty: p.faculty, study_program: p.study_program, ...i }));
      if (p.full_name) setExtra((x) => ({ ...x, lecturer_input: x.lecturer_input || p.full_name }));
    }
  }, [me?.profile]);

  const pickInst = (x) => {
    const d = x.data;
    setIdentity((i) => ({ ...i, institution: d.institution, faculty: d.faculty, study_program: d.study_program, level: d.level || i.level, curriculum: d.curriculum, document_code: d.document_code, logo_path: d.logo_path }));
    setSign({ kaprodi: { name: d.kaprodi_name, id_number: d.kaprodi_id }, dean: { name: d.dean_name, id_number: d.dean_id }, qa: { name: d.qa_name, id_number: d.qa_id } });
  };
  const pickCourse = (x) => {
    const d = x.data;
    setIdentity((i) => ({ ...i, course_name: d.course_name, course_code: d.course_code, course_group: d.course_group, sks_t: d.sks_t, sks_p: d.sks_p, semester: d.semester, description_input: d.description }));
    setExtra((e) => ({ ...e, prerequisite_text: d.prerequisites || e.prerequisite_text }));
    const codes = String(d.cpl_codes || "").split(/[,;\s]+/).filter(Boolean);
    if (codes.length) setCpl(m.cpl.filter((c) => codes.includes(c.data.code)).map((c) => ({ code: c.data.code, description: c.data.description })));
  };
  const toggleBank = (c) => setCpl((cur) => (cur.some((x) => x.code === c.code) ? cur.filter((x) => x.code !== c.code) : [...cur, { code: c.code, description: c.description }]));

  const create = async (auto) => {
    if (!identity.course_name) { toast.error("Nama mata kuliah wajib diisi"); setStep(0); return; }
    setCreating(true);
    const lead = { name: me?.profile?.full_name || "", id_number: me?.profile?.nidn || me?.profile?.nip || "" };
    try {
      const { data } = await api.post("/rps", {
        identity: { ...identity, ...extra }, weeks: Number(weeks) || 16, cpl, graduate_profile: gp,
        authorization: { developer: lead, qa: sign.qa || {}, kaprodi: sign.kaprodi || {} },
        endorsement: { lecturer: lead, kaprodi: sign.kaprodi || {}, dean: sign.dean || {} },
      });
      toast.success("RPS berhasil dibuat");
      nav(`/rps/${data.id}${auto ? "?autogen=1" : ""}`);
    } catch (e) { toast.error(errMsg(e)); setCreating(false); }
  };

  return (
    <div className="p-4 sm:p-8 max-w-5xl mx-auto">
      <h1 className="font-serif-display text-3xl font-bold">Buat RPS Baru</h1>
      <p className="text-sm text-[#6B7280] mt-1">Lengkapi informasi dasar; Asisten AI akan membantu menyusun bagian A–P.</p>
      <div className="flex gap-2 mt-6 mb-6 overflow-x-auto">
        {STEPS.map((s, i) => (
          <button key={s} onClick={() => setStep(i)} data-testid={`wizard-tab-${i}`} className={`flex items-center gap-2 px-3 py-2 rounded-full text-sm whitespace-nowrap border transition-colors ${i === step ? "bg-[#7F0020] text-white border-[#7F0020]" : i < step ? "bg-[#FEFCE8] border-[#F3E5AB]" : "bg-white"}`}>
            <span className={`w-5 h-5 rounded-full text-[11px] grid place-items-center ${i === step ? "bg-[#D4AF37] text-[#5B0017]" : "bg-[#F4F5F7]"}`}>{i < step ? <Check className="w-3 h-3" /> : i + 1}</span>{s}
          </button>
        ))}
      </div>
      <div className="bg-white rounded-xl border p-5 sm:p-8 fade-up" key={step}>
        {step === 0 && (
          <div className="space-y-6" data-testid="wizard-step-identity">
            <div className="grid sm:grid-cols-2 gap-4">
              <Picker label="Gunakan data Perguruan Tinggi/Prodi" items={m.institutions} title={(d) => `${d.study_program || "-"} — ${d.institution || ""}`} onPick={pickInst} testid="wizard-pick-institution" />
              <Picker label="Gunakan data Mata Kuliah" items={m.courses} title={(d) => `${d.course_code || ""} ${d.course_name || ""}`} onPick={pickCourse} testid="wizard-pick-course" />
            </div>
            <IdentityForm identity={identity} onChange={setIdentity} />
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Dosen pengampu (satu per baris)" textarea rows={3} value={extra.lecturer_input} onChange={(v) => setExtra({ ...extra, lecturer_input: v })} testid="wizard-lecturers-input" />
              <Field label="Mata kuliah prasyarat (satu per baris)" textarea rows={3} value={extra.prerequisite_text} onChange={(v) => setExtra({ ...extra, prerequisite_text: v })} testid="wizard-prereq-input" />
            </div>
            <Field label="Deskripsi mata kuliah (opsional, membantu AI)" textarea rows={3} value={identity.description_input} onChange={(v) => setIdentity({ ...identity, description_input: v })} testid="wizard-description-input" />
          </div>
        )}
        {step === 1 && (
          <div className="grid md:grid-cols-3 gap-4" data-testid="wizard-step-level">
            {Object.entries(LEVELS).map(([k, v]) => (
              <button key={k} onClick={() => setIdentity({ ...identity, level: k })} data-testid={`wizard-level-${k}`}
                className={`text-left rounded-xl border-2 p-5 transition-colors ${identity.level === k ? "border-[#7F0020] bg-[#FFF1F2]" : "border-[#E5E7EB] hover:border-[#D4AF37]"}`}>
                <span className="font-serif-display text-3xl font-bold text-[#7F0020]">{k}</span>
                <p className="font-semibold mt-2">{v.label}</p>
                <p className="text-sm text-[#6B7280] mt-2 leading-relaxed">{v.desc}</p>
              </button>
            ))}
            <p className="md:col-span-3 text-xs text-[#6B7280]">Jenjang memengaruhi kedalaman CPMK, Sub-CPMK, materi, metode, tugas, dan instrumen penilaian yang disusun AI.</p>
          </div>
        )}
        {step === 2 && (
          <div className="space-y-6" data-testid="wizard-step-cpl">
            {!!m.graduate_profiles.length && (
              <div className="space-y-1.5"><Label className="text-xs font-semibold">Profil Lulusan</Label>
                <Select value={gp} onValueChange={setGp}><SelectTrigger className="bg-white" data-testid="wizard-graduate-profile"><SelectValue placeholder="Pilih profil lulusan" /></SelectTrigger>
                  <SelectContent>{m.graduate_profiles.map((g) => <SelectItem key={g.id} value={`${g.data.code || ""} ${g.data.description || ""}`.trim()}>{g.data.code} {g.data.description?.slice(0, 70)}</SelectItem>)}</SelectContent></Select></div>
            )}
            {!!m.cpl.length && (
              <div><Label className="text-xs font-semibold">Pilih dari bank CPL</Label>
                <div className="grid gap-2 mt-2 max-h-64 overflow-y-auto">{m.cpl.map((c) => {
                  const on = cpl.some((x) => x.code === c.data.code);
                  return <button key={c.id} onClick={() => toggleBank(c.data)} className={`text-left rounded-lg border p-3 text-sm ${on ? "border-[#7F0020] bg-[#FFF1F2]" : "hover:border-[#D4AF37]"}`} data-testid="wizard-cpl-bank-item"><b>{c.data.code}</b> — {c.data.description}</button>;
                })}</div></div>
            )}
            <div><Label className="text-xs font-semibold">CPL yang dibebankan</Label>
              <div className="mt-2"><EditableTable testid="wizard-cpl-table" minWidth={500} rows={cpl} onChange={setCpl} newRow={(n) => ({ code: `CPL-${n + 1}`, description: "" })} addLabel="Tambah CPL manual"
                columns={[{ key: "code", label: "Kode CPL", width: 120, rows: 1 }, { key: "description", label: "Rumusan CPL" }]} /></div>
              <p className="text-xs text-[#6B7280] mt-2">Bila dikosongkan, AI akan mengusulkan CPL yang harus Anda sesuaikan dengan CPL resmi prodi.</p></div>
            <div className="w-48"><Field label="Jumlah pertemuan" type="number" value={weeks} onChange={setWeeks} hint="Bawaan 16 pertemuan (termasuk UTS & UAS)" testid="wizard-weeks-input" /></div>
          </div>
        )}
        {step === 3 && (
          <div className="grid md:grid-cols-2 gap-5" data-testid="wizard-step-start">
            <button disabled={creating} onClick={() => create(true)} className="text-left rounded-xl border-2 border-[#7F0020] bg-[#7F0020] text-white p-6 hover:bg-[#5B0017] transition-colors disabled:opacity-60" data-testid="wizard-create-ai-btn">
              <Sparkles className="w-7 h-7 text-[#D4AF37]" /><p className="font-serif-display text-xl font-bold mt-3">Susun lengkap dengan AI</p>
              <p className="text-sm text-white/80 mt-2">Asisten AI menyusun bagian C–P secara bertahap. Anda dapat memeriksa dan menyunting seluruh hasil.</p>
            </button>
            <button disabled={creating} onClick={() => create(false)} className="text-left rounded-xl border-2 p-6 hover:border-[#D4AF37] transition-colors disabled:opacity-60" data-testid="wizard-create-manual-btn">
              <SquarePen className="w-7 h-7 text-[#7F0020]" /><p className="font-serif-display text-xl font-bold mt-3">Susun bertahap</p>
              <p className="text-sm text-[#6B7280] mt-2">Buka editor dan isi bagian satu per satu, gunakan AI hanya pada bagian yang diperlukan.</p>
            </button>
            <div className="md:col-span-2 rounded-lg bg-[#FAF7F2] p-4 text-sm"><b>{identity.course_name || "(nama MK belum diisi)"}</b> · {identity.course_code} · {LEVELS[identity.level]?.label} · {identity.sks_t} SKS T / {identity.sks_p} SKS P · {cpl.length} CPL · {weeks} pertemuan</div>
          </div>
        )}
        <div className="flex justify-between mt-8">
          <Button variant="outline" disabled={step === 0} onClick={() => setStep(step - 1)} data-testid="wizard-prev-btn"><ChevronLeft className="w-4 h-4 mr-1" />Sebelumnya</Button>
          {step < 3 && <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={() => setStep(step + 1)} data-testid="wizard-next-btn">Berikutnya<ChevronRight className="w-4 h-4 ml-1" /></Button>}
        </div>
      </div>
    </div>
  );
}
