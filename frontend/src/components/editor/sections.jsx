import { useEffect, useState } from "react";
import { Clock, ImagePlus, Info } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AiButton, EditableTable, Field, ListEditor, SectionHeader, WeightIndicator } from "@/components/editor/fields";
import { LEVELS, errMsg, useApi, useMe } from "@/lib/api";
import { CodePicker, ComponentSelect, CoverageNote, WeightSyncPanel } from "@/components/editor/obe";
import { codesIn, components, subText } from "@/lib/obe";

export const LogoField = ({ path, onChange }) => {
  const api = useApi();
  const [src, setSrc] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let url;
    if (!path) { setSrc(null); return; }
    api.get(`/files/${path}`, { responseType: "blob" }).then((r) => { url = URL.createObjectURL(r.data); setSrc(url); }).catch(() => setSrc(null));
    return () => url && URL.revokeObjectURL(url);
  }, [path, api]);
  const upload = async (f) => {
    if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    setBusy(true);
    try { const { data } = await api.post("/uploads/logo", fd); onChange(data.path); toast.success("Logo berhasil diunggah"); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-1.5">
      <Label className="text-xs font-semibold">Logo Perguruan Tinggi</Label>
      <div className="flex items-center gap-3">
        <div className="w-16 h-16 rounded border bg-[#E9EDF3] grid place-items-center overflow-hidden">{src ? <img src={src} alt="Logo" className="max-w-full max-h-full" data-testid="logo-preview" /> : <span className="text-[10px] font-bold text-[#6B7280]">LOGO</span>}</div>
        <label className="cursor-pointer inline-flex items-center gap-2 text-sm border rounded-md px-3 py-2 bg-white hover:bg-[#FAF7F2]">
          <ImagePlus className="w-4 h-4" />{busy ? "Mengunggah…" : "Unggah PNG/JPG"}
          <input type="file" accept="image/png,image/jpeg" className="hidden" onChange={(e) => upload(e.target.files?.[0])} data-testid="logo-upload-input" />
        </label>
        {path && <Button variant="ghost" size="sm" onClick={() => onChange("")} data-testid="logo-remove-btn">Hapus</Button>}
      </div>
    </div>
  );
};

export const IdentityForm = ({ identity, onChange }) => {
  const set = (k) => (v) => onChange({ ...identity, [k]: v });
  return (
    <div className="space-y-5">
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label="Perguruan Tinggi" value={identity.institution} onChange={set("institution")} testid="identity-institution" />
        <Field label="Fakultas / UPPS / Program Pascasarjana" value={identity.faculty} onChange={set("faculty")} testid="identity-faculty" />
        <Field label="Program Studi" value={identity.study_program} onChange={set("study_program")} testid="identity-study-program" />
        <div className="space-y-1.5">
          <Label className="text-xs font-semibold">Jenjang Pendidikan</Label>
          <Select value={identity.level || "S1"} onValueChange={set("level")}>
            <SelectTrigger className="bg-white" data-testid="identity-level-select"><SelectValue /></SelectTrigger>
            <SelectContent>{Object.entries(LEVELS).map(([k, v]) => <SelectItem key={k} value={k} data-testid={`level-option-${k}`}>{v.label}</SelectItem>)}</SelectContent>
          </Select>
        </div>
        <Field label="Kurikulum" value={identity.curriculum} onChange={set("curriculum")} placeholder="Mis. Kurikulum OBE 2025" testid="identity-curriculum" />
        <Field label="Kode Dokumen" value={identity.document_code} onChange={set("document_code")} testid="identity-document-code" />
      </div>
      <div className="grid sm:grid-cols-3 gap-4">
        <Field label="Nama Mata Kuliah" value={identity.course_name} onChange={set("course_name")} testid="identity-course-name" />
        <Field label="Kode MK" value={identity.course_code} onChange={set("course_code")} testid="identity-course-code" />
        <Field label="Rumpun MK" value={identity.course_group} onChange={set("course_group")} placeholder="Wajib/Pilihan" testid="identity-course-group" />
        <Field label="SKS Teori (T)" type="number" value={identity.sks_t} onChange={set("sks_t")} testid="identity-sks-t" />
        <Field label="SKS Praktik (P)" type="number" value={identity.sks_p} onChange={set("sks_p")} testid="identity-sks-p" />
        <Field label="Semester" value={identity.semester} onChange={set("semester")} testid="identity-semester" />
        <Field label="Tahun Akademik" value={identity.academic_year} onChange={set("academic_year")} placeholder="2026/2027" testid="identity-academic-year" />
        <Field label="Tanggal Penyusunan" value={identity.compile_date} onChange={set("compile_date")} placeholder="Mis. 5 Desember 2026" testid="identity-compile-date" />
        <Field label="Bahasa" value={identity.language} onChange={set("language")} testid="identity-language" />
        <Field label="Moda" value={identity.mode} onChange={set("mode")} placeholder="Luring / Daring / Bauran" testid="identity-mode" />
      </div>
      <LogoField path={identity.logo_path} onChange={set("logo_path")} />
    </div>
  );
};

export const SectionA = ({ rps, update }) => (
  <div>
    <SectionHeader letter="A" title="IDENTITAS MATA KULIAH" desc="Identitas dipakai pada kop dokumen, bagian A, serta identitas naskah UTS/UAS." />
    <IdentityForm identity={rps.identity} onChange={(identity) => update({ identity })} />
    <div className="mt-5"><Field label="Deskripsi awal / catatan untuk AI (opsional)" textarea value={rps.identity.description_input} onChange={(v) => update({ identity: { ...rps.identity, description_input: v } })} testid="identity-description-input" /></div>
  </div>
);

export const SignatureEditor = ({ labels, values, onChange, testid }) => (
  <div className="grid md:grid-cols-3 gap-4" data-testid={testid}>
    {Object.keys(labels).map((k) => {
      const v = values?.[k] || {};
      const set = (f) => (x) => onChange({ labels, values: { ...values, [k]: { ...v, [f]: x } } });
      return (
        <div key={k} className="rounded-lg border border-[#E5E7EB] p-4 space-y-3 bg-[#FAF7F2]">
          <Field label="Jabatan (dapat disesuaikan)" value={labels[k]} onChange={(x) => onChange({ labels: { ...labels, [k]: x }, values })} testid={`${testid}-${k}-label`} />
          <Field label="Nama" value={v.name} onChange={set("name")} testid={`${testid}-${k}-name`} />
          <Field label="NIP / NIDN" value={v.id_number} onChange={set("id_number")} testid={`${testid}-${k}-id`} />
          <Field label="Tanggal pengesahan" value={v.date} onChange={set("date")} placeholder="Kosongkan bila belum disahkan" testid={`${testid}-${k}-date`} />
        </div>
      );
    })}
  </div>
);

const SignNote = () => (
  <p className="mt-4 flex gap-2 text-xs text-[#6B7280]"><Info className="w-4 h-4 shrink-0 text-[#B38F24]" />Kolom tanda tangan selalu dibiarkan kosong pada dokumen. Isi tanggal hanya bila dokumen benar-benar telah disahkan.</p>
);

export const SectionB = ({ rps, update }) => (
  <div>
    <SectionHeader letter="B" title="OTORISASI / PENGESAHAN" desc="Pejabat/koordinator dapat disesuaikan dengan tata kelola perguruan tinggi." />
    <SignatureEditor testid="authorization" labels={rps.authorization_labels} values={rps.authorization} onChange={({ labels, values }) => update({ authorization_labels: labels, authorization: values })} />
    <SignNote />
  </div>
);

export const SectionN = ({ rps, update }) => (
  <div>
    <SectionHeader letter="N" title="PENGESAHAN" />
    <SignatureEditor testid="endorsement" labels={rps.endorsement_labels} values={rps.endorsement} onChange={({ labels, values }) => update({ endorsement_labels: labels, endorsement: values })} />
    <SignNote />
    <div className="mt-6 flex items-center gap-3 rounded-lg border p-4">
      <Switch checked={rps.show_notes !== false} onCheckedChange={(v) => update({ show_notes: v })} data-testid="show-notes-switch" />
      <div><p className="text-sm font-semibold">Tampilkan "Catatan / Petunjuk Pengisian" dari template</p><p className="text-xs text-[#6B7280]">Bagian catatan template disertakan setelah Pengesahan pada dokumen ekspor.</p></div>
    </div>
  </div>
);

const CodeOptions = ({ options, value, onChange, testid }) => (
  <div className="flex flex-wrap gap-1.5" data-testid={testid}>
    {options.map((o) => {
      const on = value.includes(o);
      return <button key={o} onClick={() => onChange(on ? value.filter((x) => x !== o) : [...value, o])} className={`text-[11px] px-2 py-1 rounded border transition-colors ${on ? "bg-[#7F0020] text-white border-[#7F0020]" : "bg-white text-[#374151] hover:border-[#D4AF37]"}`} data-testid={`${testid}-${o}`}>{o}</button>;
    })}
    {!options.length && <span className="text-xs text-[#6B7280]">Isi CPL dahulu</span>}
  </div>
);

export const SectionC = ({ rps, update, gen, busy }) => {
  const cplCodes = rps.cpl.map((c) => c.code).filter(Boolean);
  const cpmkCodes = rps.cpmk.map((c) => c.code).filter(Boolean);
  return (
    <div className="space-y-8">
      <SectionHeader letter="C" title="CAPAIAN PEMBELAJARAN" desc="Profil Lulusan → CPL → CPMK → Sub-CPMK. Rumusan harus jelas, terukur, dan dapat diamati.">
        <AiButton label="Analisis CPL" busy={busy === "cpl"} onRun={(o) => gen("cpl", o)} testid="ai-generate-cpl" />
        <AiButton label="Rumuskan CPMK & Sub-CPMK" busy={busy === "cp"} onRun={(o) => gen("cp", o)} testid="ai-generate-cp" />
      </SectionHeader>
      <Field label="Profil Lulusan terkait (opsional)" textarea rows={2} value={rps.graduate_profile} onChange={(v) => update({ graduate_profile: v })} testid="graduate-profile-input" />
      <div>
        <h3 className="font-semibold text-sm mb-2">CPL Program Studi yang dibebankan pada mata kuliah</h3>
        <EditableTable testid="cpl-table" minWidth={500} rows={rps.cpl} onChange={(cpl) => update({ cpl })} newRow={(n) => ({ code: `CPL-${n + 1}`, description: "" })} addLabel="Tambah CPL"
          columns={[{ key: "code", label: "Kode CPL", width: 120, rows: 1 }, { key: "description", label: "Rumusan CPL", rows: 2 }]} />
        {rps.cpl_analysis && <div className="mt-3 rounded-lg bg-[#FEFCE8] border border-[#F3E5AB] p-4 text-sm leading-relaxed" data-testid="cpl-analysis"><p className="font-semibold text-[#7F0020] mb-1">Analisis CPL (AI)</p>{rps.cpl_analysis}</div>}
      </div>
      <div>
        <h3 className="font-semibold text-sm mb-2">Capaian Pembelajaran Mata Kuliah (CPMK)</h3>
        <div className="space-y-3" data-testid="cpmk-list">
          {rps.cpmk.map((c, i) => (
            <div key={i} className="rounded-lg border p-3 grid md:grid-cols-[110px_1fr_220px_auto] gap-3 items-start bg-white" data-testid={`cpmk-row-${i}`}>
              <Input value={c.code} onChange={(e) => update({ cpmk: rps.cpmk.map((x, n) => (n === i ? { ...x, code: e.target.value } : x)) })} className="text-sm" data-testid={`cpmk-code-${i}`} />
              <textarea className="cell-input border-[#E5E7EB]" rows={2} value={c.description} onChange={(e) => update({ cpmk: rps.cpmk.map((x, n) => (n === i ? { ...x, description: e.target.value } : x)) })} data-testid={`cpmk-desc-${i}`} />
              <div><p className="text-[10px] text-[#6B7280] mb-1">Dipetakan ke CPL</p><CodeOptions testid={`cpmk-cpl-${i}`} options={cplCodes} value={c.cpl_codes || []} onChange={(v) => update({ cpmk: rps.cpmk.map((x, n) => (n === i ? { ...x, cpl_codes: v } : x)) })} /></div>
              <Button variant="ghost" size="sm" onClick={() => update({ cpmk: rps.cpmk.filter((_, n) => n !== i) })} data-testid={`cpmk-delete-${i}`}>Hapus</Button>
            </div>
          ))}
          <Button variant="outline" size="sm" onClick={() => update({ cpmk: [...rps.cpmk, { code: `CPMK-${rps.cpmk.length + 1}`, description: "", cpl_codes: [] }] })} data-testid="cpmk-add">Tambah CPMK</Button>
        </div>
      </div>
      <div>
        <h3 className="font-semibold text-sm mb-2">Sub-CPMK</h3>
        <div className="space-y-2" data-testid="subcpmk-list">
          {rps.sub_cpmk.map((s, i) => (
            <div key={i} className="rounded-lg border p-2 grid md:grid-cols-[140px_1fr_150px_auto] gap-2 items-start bg-white">
              <Input value={s.code} onChange={(e) => update({ sub_cpmk: rps.sub_cpmk.map((x, n) => (n === i ? { ...x, code: e.target.value } : x)) })} className="text-sm" data-testid={`subcpmk-code-${i}`} />
              <textarea className="cell-input border-[#E5E7EB]" rows={2} value={s.description} onChange={(e) => update({ sub_cpmk: rps.sub_cpmk.map((x, n) => (n === i ? { ...x, description: e.target.value } : x)) })} data-testid={`subcpmk-desc-${i}`} />
              <Select value={s.cpmk_code || ""} onValueChange={(v) => update({ sub_cpmk: rps.sub_cpmk.map((x, n) => (n === i ? { ...x, cpmk_code: v } : x)) })}>
                <SelectTrigger className="bg-white text-xs" data-testid={`subcpmk-cpmk-${i}`}><SelectValue placeholder="CPMK" /></SelectTrigger>
                <SelectContent>{cpmkCodes.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
              </Select>
              <Button variant="ghost" size="sm" onClick={() => update({ sub_cpmk: rps.sub_cpmk.filter((_, n) => n !== i) })}>Hapus</Button>
            </div>
          ))}
          <Button variant="outline" size="sm" onClick={() => update({ sub_cpmk: [...rps.sub_cpmk, { code: `Sub-CPMK-${rps.sub_cpmk.length + 1}`, description: "", cpmk_code: cpmkCodes[0] || "" }] })} data-testid="subcpmk-add">Tambah Sub-CPMK</Button>
        </div>
      </div>
      <MappingMatrix rps={rps} />
    </div>
  );
};

const MappingMatrix = ({ rps }) => (
  <div>
    <h3 className="font-semibold text-sm mb-2">Matriks Pemetaan CPL – CPMK – Sub-CPMK</h3>
    <div className="overflow-x-auto rounded-lg border" data-testid="mapping-matrix">
      <table className="w-full text-xs border-collapse">
        <thead><tr><th className="bg-[#D9D9D9] p-2 text-left">CPMK / Sub-CPMK</th>{rps.cpl.map((c) => <th key={c.code} className="bg-[#D9D9D9] p-2">{c.code}</th>)}</tr></thead>
        <tbody>
          {rps.cpmk.map((c) => [
            <tr key={c.code} className="border-t bg-[#FAF7F2]"><td className="p-2 font-semibold">{c.code}</td>{rps.cpl.map((p) => <td key={p.code} className="text-center text-[#7F0020] font-bold">{(c.cpl_codes || []).includes(p.code) ? "✓" : ""}</td>)}</tr>,
            ...rps.sub_cpmk.filter((s) => s.cpmk_code === c.code).map((s) => <tr key={s.code + c.code} className="border-t"><td className="p-2 pl-6">{s.code}</td>{rps.cpl.map((p) => <td key={p.code} className="text-center text-[#7F0020]">{(c.cpl_codes || []).includes(p.code) ? "✓" : ""}</td>)}</tr>),
          ])}
          {!rps.cpmk.length && <tr><td className="p-4 text-[#6B7280]" colSpan={rps.cpl.length + 1}>Matriks akan terisi otomatis setelah CPMK dan Sub-CPMK dirumuskan.</td></tr>}
        </tbody>
      </table>
    </div>
  </div>
);

export const SectionD = ({ rps, update, gen, busy }) => (
  <div>
    <SectionHeader letter="D" title="DESKRIPSI SINGKAT MATA KULIAH"><AiButton busy={busy === "description"} onRun={(o) => gen("description", o)} /></SectionHeader>
    <Field label="Deskripsi Mata Kuliah" textarea rows={9} value={rps.description} onChange={(v) => update({ description: v })} testid="description-input" />
  </div>
);

export const SectionE = ({ rps, update, gen, busy }) => (
  <div>
    <SectionHeader letter="E" title="BAHAN KAJIAN / MATERI PEMBELAJARAN"><AiButton busy={busy === "materials"} onRun={(o) => gen("materials", o)} /></SectionHeader>
    <EditableTable testid="materials-table" minWidth={600} rows={rps.materials} onChange={(materials) => update({ materials })} newRow={() => ({ topic: "", scope: "" })} addLabel="Tambah bahan kajian"
      columns={[{ key: "topic", label: "Bahan Kajian / Pokok Bahasan", width: "35%", rows: 2 }, { key: "scope", label: "Uraian / Ruang Lingkup Materi", rows: 3 }]} />
  </div>
);

export const SectionRefs = ({ rps, update, gen, busy, letter = "F" }) => {
  const refs = rps.references || { main: [], supporting: [] };
  return (
    <div>
      <SectionHeader letter={letter} title="REFERENSI" desc="Daftar referensi utama dan pendukung (bagian L Daftar Referensi tidak digunakan agar tidak ganda). Verifikasi setiap referensi hasil AI sebelum digunakan.">
        <AiButton label="Rekomendasikan referensi" busy={busy === "references"} onRun={(o) => gen("references", o)} testid={`ai-generate-references-${letter}`} />
      </SectionHeader>
      <div className="grid lg:grid-cols-2 gap-6">
        <div><h3 className="font-semibold text-sm mb-2">Referensi Utama / Wajib</h3><ListEditor testid={`refs-main-${letter}`} items={refs.main} onChange={(main) => update({ references: { ...refs, main } })} placeholder="Penulis (Tahun). Judul. Penerbit." /></div>
        <div><h3 className="font-semibold text-sm mb-2">Referensi Pendukung</h3><ListEditor testid={`refs-supporting-${letter}`} items={refs.supporting} onChange={(supporting) => update({ references: { ...refs, supporting } })} placeholder="Penulis (Tahun). Judul. Penerbit." /></div>
      </div>
    </div>
  );
};

export const SectionG = ({ rps, update }) => (
  <div>
    <SectionHeader letter="G" title="DOSEN PENGAMPU DAN MATA KULIAH PRASYARAT" />
    <div className="grid lg:grid-cols-2 gap-6">
      <div><h3 className="font-semibold text-sm mb-2">Dosen Pengampu / Tim Dosen</h3><ListEditor testid="lecturers" items={rps.lecturers} onChange={(lecturers) => update({ lecturers })} placeholder="Nama dan gelar dosen" /></div>
      <div><h3 className="font-semibold text-sm mb-2">Mata Kuliah Prasyarat</h3><ListEditor testid="prerequisites" items={rps.prerequisite_courses} onChange={(prerequisite_courses) => update({ prerequisite_courses })} placeholder="Nama mata kuliah prasyarat" /></div>
    </div>
  </div>
);

const WEEK_COLS = [
  { key: "week", label: "Minggu ke-", width: 60, rows: 1 }, { key: "sub_cpmk", label: "Sub-CPMK (target kemampuan)", width: 180, rows: 4 },
  { key: "material", label: "Materi / Bahan Kajian", width: 170, rows: 4 }, { key: "method", label: "Metode / Bentuk Pembelajaran", width: 150, rows: 4 },
  { key: "activity", label: "Pengalaman Belajar / Aktivitas Mahasiswa", width: 190, rows: 4 }, { key: "time_allocation", label: "Alokasi Waktu*", width: 120, rows: 4 },
  { key: "assessment", label: "Penilaian: Teknik & Kriteria", width: 180, rows: 4 }, { key: "weight", label: "Bobot (%)", width: 70, rows: 1 },
  { key: "component", label: "Komponen Penilaian (untuk sinkronisasi)", width: 130 },
  { key: "reference", label: "Referensi", width: 130, rows: 4 },
];

const weekColumns = (rps) => WEEK_COLS.map((c) => {
  if (c.key === "sub_cpmk") return { ...c, render: (r, i, patch) => (
    <div className="space-y-1">
      <CodePicker testid={`weekly-sub-picker-${i}`} options={rps.sub_cpmk} value={r.sub_cpmk_codes?.length ? r.sub_cpmk_codes : codesIn(r.sub_cpmk, rps.sub_cpmk.map((x) => x.code))} onChange={(codes) => patch({ sub_cpmk_codes: codes, sub_cpmk: subText(rps, codes) })} />
      <textarea className="cell-input" rows={3} value={r.sub_cpmk ?? ""} onChange={(e) => patch({ sub_cpmk: e.target.value })} data-testid={`weekly-table-${i}-sub_cpmk`} />
    </div>) };
  if (c.key === "component") return { ...c, render: (r, i, patch) => <ComponentSelect testid={`weekly-component-${i}`} value={r.component} options={components(rps)} onChange={(v) => patch({ component: v })} /> };
  return c;
});

const timeAlloc = (i, sks) => {
  const t = Number(i.sks_t) || 0; const p = Number(i.sks_p) || 0; const c = sks || { tm: 50, pt: 60, bm: 60, praktik: 170 };
  const parts = [];
  if (t) parts.push(`TM: ${t}×${c.tm}'; PT: ${t}×${c.pt}'; BM: ${t}×${c.bm}'`);
  if (p) parts.push(`Praktik: ${p}×${c.praktik}'`);
  return parts.join("; ") || "TM: ...; PT: ...; BM: ...";
};

export const SectionH = ({ rps, update, gen, busy }) => {
  const me = useMe();
  const [count, setCount] = useState(rps.weekly_plan.length);
  useEffect(() => setCount(rps.weekly_plan.length), [rps.weekly_plan.length]);
  const alloc = timeAlloc(rps.identity, me?.sks);
  const blank = (n) => ({ week: String(n + 1), sub_cpmk: "", sub_cpmk_codes: [], material: "", method: "", activity: "", time_allocation: alloc, assessment: "", weight: "", component: "", reference: "" });
  const applyCount = () => {
    const n = Math.max(1, Math.min(40, Number(count) || 16));
    const cur = rps.weekly_plan;
    update({ weekly_plan: n <= cur.length ? cur.slice(0, n) : [...cur, ...Array.from({ length: n - cur.length }, (_, k) => blank(cur.length + k))] });
  };
  return (
    <div>
      <SectionHeader letter="H" title="RENCANA PEMBELAJARAN SEMESTER" desc="Rencana disusun per minggu/pertemuan dengan keterkaitan Sub-CPMK, materi, metode, aktivitas, alokasi waktu, penilaian, bobot, dan referensi.">
        <AiButton label="Susun rencana mingguan" busy={busy === "weekly_plan"} onRun={(o) => gen("weekly_plan", o)} testid="ai-generate-weekly" />
      </SectionHeader>
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <div className="w-36"><Field label="Jumlah pertemuan" type="number" value={count} onChange={setCount} testid="weekly-count-input" /></div>
        <Button variant="outline" size="sm" onClick={applyCount} data-testid="weekly-count-apply">Terapkan</Button>
        <Button variant="outline" size="sm" onClick={() => update({ weekly_plan: rps.weekly_plan.map((w) => ({ ...w, time_allocation: alloc })) })} data-testid="weekly-time-fill"><Clock className="w-4 h-4 mr-1" />Isi alokasi waktu ({alloc})</Button>
        <Button variant="outline" size="sm" onClick={() => update({ weekly_plan: rps.weekly_plan.map((w, n) => ({ ...w, week: String(n + 1) })) })} data-testid="weekly-renumber">Urutkan ulang nomor</Button>
        <WeightIndicator rows={rps.weekly_plan} label="Total bobot mingguan" testid="weekly-total-indicator" />
      </div>
      <div className="space-y-3 mb-4"><CoverageNote rps={rps} kind="plan" /><WeightSyncPanel rps={rps} update={update} /></div>
      <EditableTable testid="weekly-table" minWidth={1500} rows={rps.weekly_plan} onChange={(weekly_plan) => update({ weekly_plan })} newRow={blank} addLabel="Tambah pertemuan" columns={weekColumns(rps)} />
      <p className="text-[11px] text-[#6B7280] mt-3">*Alokasi waktu memuat beban belajar mahasiswa sesuai bobot SKS: tatap muka (TM), penugasan terstruktur (PT), dan belajar mandiri (BM). Konversi menit per SKS dapat diatur administrator sesuai ketentuan yang berlaku.</p>
    </div>
  );
};

export const SectionI = ({ rps, update, gen, busy }) => (
  <div>
    <SectionHeader letter="I" title="RANCANGAN PENILAIAN / ASESMEN"><AiButton busy={busy === "assessment"} onRun={(o) => gen("assessment", o)} /></SectionHeader>
    <div className="mb-3 space-y-3"><WeightIndicator rows={rps.assessment_plan} /><WeightSyncPanel rps={rps} update={update} testid="weight-sync-panel-i" /></div>
    <EditableTable testid="assessment-table" rows={rps.assessment_plan} onChange={(assessment_plan) => update({ assessment_plan })} newRow={() => ({ component: "", technique: "", indicator: "", weight: "" })} addLabel="Tambah komponen"
      columns={[{ key: "component", label: "Komponen Penilaian", width: "22%" }, { key: "technique", label: "Teknik / Instrumen", width: "22%" }, { key: "indicator", label: "Indikator / Kriteria", rows: 3 }, { key: "weight", label: "Bobot (%)", width: 90, rows: 1 }]} />
  </div>
);

export const SectionJ = ({ rps, update, gen, busy }) => (
  <div>
    <SectionHeader letter="J" title="RUBRIK PENILAIAN" desc="Tingkatan: Sangat Baik, Baik, Cukup, Perlu Perbaikan."><AiButton label="Buat rubrik" busy={busy === "rubric"} onRun={(o) => gen("rubric", o)} /></SectionHeader>
    <div className="mb-3"><WeightIndicator rows={rps.rubric} label="Total bobot rubrik" testid="rubric-total-indicator" /></div>
    <EditableTable testid="rubric-table" minWidth={1000} rows={rps.rubric} onChange={(rubric) => update({ rubric })} newRow={() => ({ aspect: "", very_good: "", good: "", fair: "", needs_improvement: "", weight: "" })} addLabel="Tambah aspek"
      columns={[{ key: "aspect", label: "Aspek yang Dinilai", width: 150, rows: 3 }, { key: "very_good", label: "Sangat Baik", rows: 4 }, { key: "good", label: "Baik", rows: 4 }, { key: "fair", label: "Cukup", rows: 4 }, { key: "needs_improvement", label: "Perlu Perbaikan", rows: 4 }, { key: "weight", label: "Bobot (%)", width: 80, rows: 1 }]} />
  </div>
);

const LEARN = [["strategy", "Strategi / pendekatan pembelajaran"], ["methods", "Metode pembelajaran"], ["media", "Media / teknologi pembelajaran"], ["activities", "Pengalaman / aktivitas belajar mahasiswa"], ["sources", "Sumber belajar utama dan pendukung"], ["inclusive", "Dukungan pembelajaran inklusif / aksesibilitas"]];

export const SectionK = ({ rps, update, gen, busy }) => (
  <div>
    <SectionHeader letter="K" title="PENGALAMAN BELAJAR, MEDIA, DAN SUMBER PEMBELAJARAN"><AiButton busy={busy === "learning"} onRun={(o) => gen("learning", o)} /></SectionHeader>
    <div className="grid gap-4">
      {LEARN.map(([k, l]) => <Field key={k} label={l} textarea rows={3} value={rps.learning_experience?.[k]} onChange={(v) => update({ learning_experience: { ...rps.learning_experience, [k]: v } })} testid={`learning-${k}`} />)}
    </div>
  </div>
);

export const SectionM = ({ rps, update, gen, busy }) => (
  <div>
    <SectionHeader letter="M" title="KETENTUAN PERKULIAHAN"><AiButton busy={busy === "rules"} onRun={(o) => gen("rules", o)} /></SectionHeader>
    <ListEditor testid="course-rules" items={rps.course_rules} onChange={(course_rules) => update({ course_rules })} placeholder="Butir ketentuan perkuliahan" addLabel="Tambah ketentuan" />
  </div>
);
