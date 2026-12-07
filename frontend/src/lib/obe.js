import { num } from "@/lib/api";

export const subText = (rps, codes) =>
  codes.map((c) => { const s = rps.sub_cpmk.find((x) => x.code === c); return s ? `${c}: ${s.description}` : c; }).join("\n");

export const components = (rps) => rps.assessment_plan.map((a) => a.component).filter(Boolean);

export const weeklySums = (weeks) =>
  weeks.reduce((m, w) => (w.component && num(w.weight) ? { ...m, [w.component]: (m[w.component] || 0) + num(w.weight) } : m), {});

const largestRemainder = (vals, total) => {
  const s = vals.reduce((a, b) => a + b, 0);
  if (s <= 0) return vals.map(() => 0);
  const raw = vals.map((v) => (v * total) / s);
  const base = raw.map(Math.floor);
  const order = raw.map((x, i) => [x - base[i], i]).sort((a, b) => b[0] - a[0]);
  for (let k = 0; k < total - base.reduce((a, b) => a + b, 0); k++) base[order[k][1]] += 1;
  return base;
};

export const syncIFromH = (rps) => {
  const sums = weeklySums(rps.weekly_plan);
  return rps.assessment_plan.map((a) => ({ ...a, weight: String(Number((sums[a.component] || 0).toFixed(2))) }));
};

export const syncHToI = (rps) => {
  const weeks = rps.weekly_plan.map((w) => ({ ...w }));
  rps.assessment_plan.forEach((a) => {
    const idx = weeks.map((w, i) => (w.component === a.component && num(w.weight) > 0 ? i : -1)).filter((i) => i >= 0);
    if (!idx.length) return;
    const vals = largestRemainder(idx.map((i) => num(weeks[i].weight)), Math.round(num(a.weight)));
    idx.forEach((i, k) => { weeks[i].weight = String(vals[k]); });
  });
  return weeks;
};

const KEYWORDS = [
  [/\buts\b|tengah semester/i, /uts|tengah/i], [/\buas\b|akhir semester/i, /uas|akhir/i],
  [/kuis|quiz|tes\b/i, /kuis|tes/i], [/tugas|proyek|project|laporan|makalah|presentasi|review/i, /tugas/i],
  [/partisipasi|aktivitas|keaktifan|diskusi/i, /partisipasi|aktivitas/i],
];

export const guessComponent = (w, comps) => {
  const text = `${w.material} ${w.assessment}`;
  for (const [re, target] of KEYWORDS) {
    if (re.test(text)) { const c = comps.find((x) => target.test(x)); if (c) return c; }
  }
  return "";
};

export const codesIn = (text, known) => known.filter((c) => new RegExp(`(?<![\\w.-])${c.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\w.])`).test(text || ""));

export const coverage = (rps) => {
  const subs = rps.sub_cpmk.map((s) => s.code).filter(Boolean);
  const cps = rps.cpmk.map((c) => c.code).filter(Boolean);
  const planned = new Set(rps.weekly_plan.flatMap((w) => (w.sub_cpmk_codes?.length ? w.sub_cpmk_codes : codesIn(w.sub_cpmk, subs))));
  const measured = new Set();
  ["exam_uts", "exam_uas"].forEach((k) => (rps[k]?.questions || []).forEach((q) => {
    const codes = q.cpmk_codes?.length ? q.cpmk_codes : codesIn(q.cpmk, [...cps, ...subs]);
    codes.forEach((c) => { measured.add(c); const s = rps.sub_cpmk.find((x) => x.code === c); if (s) measured.add(s.cpmk_code); });
  }));
  return { unplanned: subs.filter((c) => !planned.has(c)), unmeasured: cps.filter((c) => !measured.has(c)) };
};
