import { Loader2, Plus, RefreshCw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AiButton, Field, SectionHeader, WeightIndicator } from "@/components/editor/fields";
import { SignatureEditor } from "@/components/editor/sections";
import { CodePicker, CoverageNote } from "@/components/editor/obe";
import { codesIn } from "@/lib/obe";

const blankQ = (n) => ({ no: n + 1, question: "", cpmk: "", cpmk_codes: [], weight: "", answer_key: "", rubric: "", max_score: "" });

export default function SectionExam({ rps, update, gen, busy, kind }) {
  const key = `exam_${kind}`;
  const exam = rps[key];
  const label = kind.toUpperCase();
  const letter = kind === "uts" ? "O" : "P";
  const set = (patch) => update({ [key]: { ...exam, ...patch } });
  const setId = (k) => (v) => set({ identity: { ...exam.identity, [k]: v } });
  const setQ = (i, k, v) => set({ questions: exam.questions.map((q, n) => (n === i ? { ...q, [k]: v } : q)) });
  const options = [...rps.cpmk, ...rps.sub_cpmk];
  const pickCodes = (i, codes) => set({ questions: exam.questions.map((q, n) => (n === i ? { ...q, cpmk_codes: codes, cpmk: codes.join(" / ") } : q)) });
  return (
    <div>
      <SectionHeader letter={letter} title={`NASKAH SOAL UJIAN ${kind === "uts" ? "TENGAH" : "AKHIR"} SEMESTER (${label})`} desc="Soal disusun berdasarkan CPMK/Sub-CPMK, lengkap dengan kunci/pedoman jawaban, rubrik, dan skor maksimal.">
        <AiButton label={`Generate soal ${label}`} withCount defaultCount={exam.questions.length || 5} busy={busy === kind} onRun={(o) => gen(kind, o)} testid={`ai-generate-${kind}`} />
      </SectionHeader>
      <h3 className="font-semibold text-sm mb-3">Identitas Ujian</h3>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
        <Field label="Hari / Tanggal" value={exam.identity.date} onChange={setId("date")} testid={`${kind}-date`} />
        <Field label="Waktu / Durasi" value={exam.identity.duration} onChange={setId("duration")} testid={`${kind}-duration`} />
        <Field label="Sifat Ujian" value={exam.identity.nature} onChange={setId("nature")} placeholder="Terbuka / Tertutup / Take-home" testid={`${kind}-nature`} />
        <Field label="Dosen Pengampu" value={exam.identity.lecturer} onChange={setId("lecturer")} placeholder="Kosong = ambil dari bagian G" testid={`${kind}-lecturer`} />
      </div>
      <Field label="Petunjuk Umum" textarea rows={3} value={exam.identity.instructions} onChange={setId("instructions")} testid={`${kind}-instructions`} />
      <div className="flex items-center justify-between mt-8 mb-3">
        <h3 className="font-semibold text-sm">Naskah Soal {label}</h3>
        <WeightIndicator rows={exam.questions} label="Total bobot soal" testid={`${kind}-total-indicator`} />
      </div>
      <div className="mb-4"><CoverageNote rps={rps} kind="exam" /></div>
      <div className="space-y-4" data-testid={`${kind}-questions`}>
        {exam.questions.map((q, i) => (
          <div key={i} className="rounded-xl border border-[#E5E7EB] bg-white p-4 fade-up" data-testid={`${kind}-question-${i}`}>
            <div className="flex items-center justify-between mb-3">
              <span className="font-serif-display font-bold text-[#7F0020]">Soal {i + 1}</span>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" disabled={!!busy} onClick={() => gen("question", { exam: kind, index: i })} data-testid={`${kind}-regenerate-${i}`}>
                  {busy === `question-${kind}-${i}` ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <RefreshCw className="w-4 h-4 mr-1" />}Buat ulang soal ini
                </Button>
                <Button size="sm" variant="ghost" onClick={() => set({ questions: exam.questions.filter((_, n) => n !== i).map((x, n) => ({ ...x, no: n + 1 })) })} data-testid={`${kind}-delete-${i}`}><Trash2 className="w-4 h-4" /></Button>
              </div>
            </div>
            <div className="grid lg:grid-cols-[1fr_260px] gap-4">
              <Field label="Rumusan Soal" textarea rows={4} value={q.question} onChange={(v) => setQ(i, "question", v)} testid={`${kind}-q-${i}-question`} />
              <div className="grid gap-3">
                <div className="space-y-1">
                  <Field label="CPMK / Sub-CPMK yang Diukur" value={q.cpmk} onChange={(v) => setQ(i, "cpmk", v)} testid={`${kind}-q-${i}-cpmk`} />
                  <CodePicker testid={`${kind}-q-${i}-cpmk-picker`} placeholder="Pilih CPMK / Sub-CPMK" options={options} value={q.cpmk_codes?.length ? q.cpmk_codes : codesIn(q.cpmk, options.map((o) => o.code))} onChange={(codes) => pickCodes(i, codes)} />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Bobot (%)" value={q.weight} onChange={(v) => setQ(i, "weight", v)} testid={`${kind}-q-${i}-weight`} />
                  <Field label="Skor Maksimal" value={q.max_score} onChange={(v) => setQ(i, "max_score", v)} testid={`${kind}-q-${i}-max`} />
                </div>
              </div>
              <Field label="Pokok Jawaban / Indikator Jawaban (Kunci)" textarea rows={4} value={q.answer_key} onChange={(v) => setQ(i, "answer_key", v)} testid={`${kind}-q-${i}-answer`} />
              <Field label="Kriteria / Rubrik Penilaian" textarea rows={4} value={q.rubric} onChange={(v) => setQ(i, "rubric", v)} testid={`${kind}-q-${i}-rubric`} />
            </div>
          </div>
        ))}
        <Button variant="outline" size="sm" onClick={() => set({ questions: [...exam.questions, blankQ(exam.questions.length)] })} data-testid={`${kind}-add-question`}><Plus className="w-4 h-4 mr-1" />Tambah soal</Button>
      </div>
      {kind === "uas" ? null : (
        <div className="mt-8">
          <h3 className="font-semibold text-sm mb-3">Pengesahan Naskah Soal (berlaku untuk UTS & UAS)</h3>
          <SignatureEditor testid="exam-sign" labels={exam.signature_labels || { lecturer: "Dosen Pengampu", kaprodi: "Koordinator Program Studi" }} values={exam.signatures || {}}
            onChange={({ labels, values }) => set({ signature_labels: labels, signatures: values })} />
        </div>
      )}
    </div>
  );
}
