import { AlertTriangle, ArrowLeftRight, CheckCircle2, ListChecks, Wand2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { num } from "@/lib/api";
import { components, coverage, guessComponent, syncHToI, syncIFromH, weeklySums } from "@/lib/obe";

export const CodePicker = ({ options, value = [], onChange, testid, placeholder = "Pilih Sub-CPMK" }) => (
  <Popover>
    <PopoverTrigger asChild>
      <button className="w-full text-left flex flex-wrap gap-1 px-1.5 py-1 rounded border border-dashed border-[#D4AF37] hover:bg-[#FEFCE8] min-h-[1.8rem]" data-testid={testid}>
        {value.length ? value.map((c) => <span key={c} className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-[#7F0020] text-white">{c}</span>) : <span className="text-[11px] text-[#B38F24] flex items-center gap-1"><ListChecks className="w-3 h-3" />{placeholder}</span>}
      </button>
    </PopoverTrigger>
    <PopoverContent className="w-80 bg-white max-h-80 overflow-y-auto p-2" align="start">
      {!options.length && <p className="text-xs text-[#6B7280] p-2">Belum ada data. Rumuskan CPMK/Sub-CPMK di bagian C.</p>}
      {options.map((o) => {
        const on = value.includes(o.code);
        return (
          <label key={o.code} className="flex gap-2 items-start p-2 rounded hover:bg-[#FAF7F2] cursor-pointer" data-testid={`${testid}-option-${o.code}`}>
            <Checkbox checked={on} onCheckedChange={() => onChange(on ? value.filter((x) => x !== o.code) : [...value, o.code].sort((a, b) => options.findIndex((x) => x.code === a) - options.findIndex((x) => x.code === b)))} className="mt-0.5" />
            <span className="text-xs"><b>{o.code}</b> {o.description}</span>
          </label>
        );
      })}
    </PopoverContent>
  </Popover>
);

export const ComponentSelect = ({ value, options, onChange, testid }) => (
  <select value={value || ""} onChange={(e) => onChange(e.target.value)} className="w-full text-[11px] border rounded px-1 py-1.5 bg-white focus:outline-none focus:border-[#D4AF37]" data-testid={testid}>
    <option value="">— Tidak dinilai —</option>
    {options.map((c) => <option key={c} value={c}>{c}</option>)}
  </select>
);

export const WeightSyncPanel = ({ rps, update, testid = "weight-sync-panel" }) => {
  const sums = weeklySums(rps.weekly_plan);
  const rows = rps.assessment_plan.filter((a) => a.component);
  const unassigned = rps.weekly_plan.filter((w) => num(w.weight) > 0 && !w.component).length;
  const ok = rows.length && !unassigned && rows.every((a) => Math.abs(num(a.weight) - (sums[a.component] || 0)) < 0.01);
  const guess = () => {
    const comps = components(rps);
    update({ weekly_plan: rps.weekly_plan.map((w) => (w.component || !num(w.weight) ? w : { ...w, component: guessComponent(w, comps) })) });
  };
  return (
    <div className={`rounded-xl border p-4 ${ok ? "border-green-200 bg-green-50/50" : "border-amber-200 bg-amber-50/50"}`} data-testid={testid}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <p className="text-sm font-semibold flex items-center gap-2">{ok ? <CheckCircle2 className="w-4 h-4 text-green-700" /> : <AlertTriangle className="w-4 h-4 text-amber-600" />}Sinkronisasi Bobot: Rencana Mingguan (H) ↔ Rancangan Penilaian (I)</p>
        <div className="flex flex-wrap gap-2">
          {!!unassigned && <Button size="sm" variant="outline" className="bg-white" onClick={guess} data-testid="guess-component-btn"><Wand2 className="w-4 h-4 mr-1" />Tetapkan komponen otomatis</Button>}
          <Button size="sm" variant="outline" className="bg-white" onClick={() => update({ assessment_plan: syncIFromH(rps) })} data-testid="sync-i-from-h-btn"><ArrowLeftRight className="w-4 h-4 mr-1" />Bobot I mengikuti H</Button>
          <Button size="sm" variant="outline" className="bg-white" onClick={() => update({ weekly_plan: syncHToI(rps) })} data-testid="sync-h-to-i-btn"><ArrowLeftRight className="w-4 h-4 mr-1" />Bobot H mengikuti I</Button>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs bg-white rounded border">
          <thead><tr className="bg-[#F4F5F7]"><th className="text-left p-2">Komponen Penilaian</th><th className="p-2">Bobot di I (%)</th><th className="p-2">Jumlah bobot di H (%)</th><th className="p-2">Status</th></tr></thead>
          <tbody>{rows.map((a) => {
            const h = sums[a.component] || 0; const same = Math.abs(num(a.weight) - h) < 0.01;
            return <tr key={a.component} className="border-t" data-testid="weight-sync-row"><td className="p-2">{a.component}</td><td className="p-2 text-center">{num(a.weight)}</td><td className="p-2 text-center">{Number(h.toFixed(2))}</td><td className={`p-2 text-center font-semibold ${same ? "text-green-700" : "text-amber-700"}`}>{same ? "Sama" : `Selisih ${Number((h - num(a.weight)).toFixed(2))}`}</td></tr>;
          })}</tbody>
        </table>
      </div>
      {!!unassigned && <p className="text-[11px] text-amber-800 mt-2">{unassigned} pertemuan berbobot belum memiliki komponen penilaian. Pilih pada kolom "Komponen Penilaian" di tabel rencana mingguan.</p>}
    </div>
  );
};

export const CoverageNote = ({ rps, kind }) => {
  const c = coverage(rps);
  const list = kind === "plan" ? c.unplanned : c.unmeasured;
  const label = kind === "plan" ? "Sub-CPMK belum terjadwal di rencana mingguan" : "CPMK belum diukur oleh soal UTS/UAS";
  return (
    <div className={`rounded-lg border px-3 py-2 text-xs flex items-start gap-2 ${list.length ? "border-amber-200 bg-amber-50 text-amber-900" : "border-green-200 bg-green-50 text-green-800"}`} data-testid={`coverage-${kind}`}>
      {list.length ? <AlertTriangle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
      {list.length ? <span><b>{label}:</b> {list.join(", ")}</span> : <span>{kind === "plan" ? "Seluruh Sub-CPMK sudah terjadwal." : "Seluruh CPMK sudah diukur oleh soal UTS/UAS."}</span>}
    </div>
  );
};
