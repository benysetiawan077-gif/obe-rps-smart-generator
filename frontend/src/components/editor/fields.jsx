import { useState } from "react";
import { ArrowDown, ArrowUp, Loader2, Plus, Sparkles, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { num } from "@/lib/api";

export const Field = ({ label, value, onChange, textarea, rows = 3, type = "text", placeholder, testid, hint }) => (
  <div className="space-y-1.5">
    <Label className="text-xs font-semibold text-[#374151]">{label}</Label>
    {textarea ? (
      <Textarea rows={rows} value={value ?? ""} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} data-testid={testid} className="bg-white text-sm" />
    ) : (
      <Input type={type} value={value ?? ""} placeholder={placeholder} onChange={(e) => onChange(type === "number" ? e.target.value : e.target.value)} data-testid={testid} className="bg-white text-sm" />
    )}
    {hint && <p className="text-[11px] text-[#6B7280]">{hint}</p>}
  </div>
);

export const AiButton = ({ label = "Generate dengan AI", onRun, busy, withCount, defaultCount = 5, testid }) => {
  const [open, setOpen] = useState(false);
  const [instruction, setInstruction] = useState("");
  const [count, setCount] = useState(defaultCount);
  const run = () => { setOpen(false); onRun({ instruction, num_questions: Number(count) || 5 }); };
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button size="sm" disabled={busy} data-testid={testid || "ai-generate-section-btn"}
          className={`bg-gradient-to-r from-[#7F0020] to-[#9E1B32] text-white hover:opacity-90 border border-[#D4AF37]/60 ${busy ? "ai-pulse" : ""}`}>
          {busy ? <Loader2 className="w-4 h-4 mr-1.5 animate-spin" /> : <Sparkles className="w-4 h-4 mr-1.5 text-[#F3E5AB]" />}
          {busy ? "Asisten AI sedang menyusun…" : label}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-80 bg-white" align="end">
        <div className="space-y-3">
          <p className="text-sm font-semibold">{label}</p>
          {withCount && <Field label="Jumlah soal" type="number" value={count} onChange={setCount} testid="ai-question-count-input" />}
          <Field label="Instruksi tambahan (opsional)" textarea rows={3} value={instruction} onChange={setInstruction}
            placeholder="Mis. tekankan studi kasus industri lokal" testid="ai-instruction-input" />
          <p className="text-[11px] text-[#6B7280]">Isi bagian ini akan diganti hasil AI. Versi sebelumnya tersimpan di Riwayat.</p>
          <Button className="w-full bg-[#7F0020] hover:bg-[#5B0017]" onClick={run} data-testid="ai-run-btn">Jalankan</Button>
        </div>
      </PopoverContent>
    </Popover>
  );
};

const move = (arr, i, d) => { const a = [...arr]; const j = i + d; if (j < 0 || j >= a.length) return a; [a[i], a[j]] = [a[j], a[i]]; return a; };

export const EditableTable = ({ columns, rows, onChange, newRow, addLabel = "Tambah baris", testid = "editable-table", minWidth = 700 }) => {
  const set = (i, k, v) => onChange(rows.map((r, n) => (n === i ? { ...r, [k]: v } : r)));
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded-lg border border-[#D1D5DB]" data-testid={testid}>
        <table className="w-full text-sm border-collapse" style={{ minWidth }}>
          <thead>
            <tr>{columns.map((c) => <th key={c.key} style={{ width: c.width }} className="bg-[#D9D9D9] text-[#1A1A1A] text-[11px] font-bold p-2 border-r border-[#BFBFBF] text-center align-middle">{c.label}</th>)}
              <th className="bg-[#D9D9D9] w-16" /></tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-[#E5E7EB] align-top bg-white hover:bg-[#FFFDF5]" data-testid={`${testid}-row-${i}`}>
                {columns.map((c) => (
                  <td key={c.key} className="border-r border-[#E5E7EB] p-0.5">
                    {c.render ? c.render(r, i, (patch) => onChange(rows.map((x, n) => (n === i ? { ...x, ...patch } : x)))) : (
                      <textarea className="cell-input" rows={c.rows || 2} value={r[c.key] ?? ""} onChange={(e) => set(i, c.key, e.target.value)} data-testid={`${testid}-${i}-${c.key}`} />
                    )}
                  </td>
                ))}
                <td className="p-1">
                  <div className="flex flex-col items-center gap-0.5">
                    <button className="p-1 text-[#6B7280] hover:text-[#7F0020]" onClick={() => onChange(move(rows, i, -1))} aria-label="Naik"><ArrowUp className="w-3.5 h-3.5" /></button>
                    <button className="p-1 text-[#6B7280] hover:text-[#7F0020]" onClick={() => onChange(move(rows, i, 1))} aria-label="Turun"><ArrowDown className="w-3.5 h-3.5" /></button>
                    <button className="p-1 text-[#6B7280] hover:text-red-700" onClick={() => onChange(rows.filter((_, n) => n !== i))} data-testid={`${testid}-delete-${i}`} aria-label="Hapus"><Trash2 className="w-3.5 h-3.5" /></button>
                  </div>
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={columns.length + 1} className="text-center text-xs text-[#6B7280] p-6">Belum ada data. Tambahkan baris atau gunakan AI.</td></tr>}
          </tbody>
        </table>
      </div>
      <Button variant="outline" size="sm" onClick={() => onChange([...rows, newRow(rows.length)])} data-testid={`${testid}-add`}><Plus className="w-4 h-4 mr-1" />{addLabel}</Button>
    </div>
  );
};

export const ListEditor = ({ items, onChange, placeholder, testid = "list-editor", addLabel = "Tambah" }) => (
  <div className="space-y-2" data-testid={testid}>
    {items.map((it, i) => (
      <div key={i} className="flex gap-2 items-start">
        <span className="text-xs text-[#6B7280] mt-2.5 w-5 text-right">{i + 1}.</span>
        <Textarea rows={2} value={it} placeholder={placeholder} onChange={(e) => onChange(items.map((x, n) => (n === i ? e.target.value : x)))} className="bg-white text-sm" data-testid={`${testid}-${i}`} />
        <button className="mt-2 p-1 text-[#6B7280] hover:text-red-700" onClick={() => onChange(items.filter((_, n) => n !== i))} aria-label="Hapus" data-testid={`${testid}-delete-${i}`}><Trash2 className="w-4 h-4" /></button>
      </div>
    ))}
    <Button variant="outline" size="sm" onClick={() => onChange([...items, ""])} data-testid={`${testid}-add`}><Plus className="w-4 h-4 mr-1" />{addLabel}</Button>
  </div>
);

export const WeightIndicator = ({ rows, field = "weight", label = "Total bobot", testid = "assessment-total-indicator" }) => {
  const total = rows.reduce((s, r) => s + num(r[field]), 0);
  const ok = Math.abs(total - 100) < 0.01;
  return (
    <div data-testid={testid} className={`inline-flex items-center gap-3 rounded-lg border px-3 py-2 text-sm ${ok ? "border-green-200 bg-green-50 text-green-800" : "border-amber-200 bg-amber-50 text-amber-800"}`}>
      <div className="w-28 h-1.5 rounded bg-white overflow-hidden"><div className={`h-full ${ok ? "bg-green-600" : "bg-amber-500"}`} style={{ width: `${Math.min(100, total)}%` }} /></div>
      <span className="font-semibold">{label}: {Number(total.toFixed(2))}%</span>
      <span className="text-xs">{ok ? "Valid" : total > 100 ? `Lebih ${Number((total - 100).toFixed(2))}%` : `Kurang ${Number((100 - total).toFixed(2))}%`}</span>
    </div>
  );
};

export const SectionHeader = ({ letter, title, children, desc }) => (
  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 pb-4 mb-5 border-b border-[#E5E7EB]">
    <div>
      <div className="flex items-center gap-2">
        <span className="text-xs font-mono font-semibold px-2 py-0.5 rounded bg-[#FFF1F2] text-[#7F0020] border border-[#E2B8C1]">{letter}</span>
        <h2 className="font-serif-display text-lg sm:text-xl font-bold text-[#7F0020]" data-testid="section-title">{title}</h2>
      </div>
      {desc && <p className="text-xs text-[#6B7280] mt-1.5 max-w-2xl">{desc}</p>}
    </div>
    <div className="flex flex-wrap gap-2">{children}</div>
  </div>
);
