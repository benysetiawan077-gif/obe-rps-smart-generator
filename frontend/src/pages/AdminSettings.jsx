import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { Loader2, Plug, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Field } from "@/components/editor/fields";
import { ROLE_LABEL, errMsg, useApi, useMe } from "@/lib/api";

const Card = ({ title, children, desc }) => (
  <div className="bg-white rounded-xl border p-5 sm:p-6 space-y-4">
    <div><h2 className="font-serif-display font-bold text-[#7F0020]">{title}</h2>{desc && <p className="text-xs text-[#6B7280] mt-1">{desc}</p>}</div>
    {children}
  </div>
);

const Users = () => {
  const api = useApi();
  const [d, setD] = useState({ users: [], roles: [] });
  const load = useCallback(() => api.get("/users").then((r) => setD(r.data)), [api]);
  useEffect(() => { load(); }, [load]);
  const change = async (u, role) => { try { await api.patch(`/users/${u.user_id}/role`, { role }); toast.success("Peran diperbarui"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card title="Pengguna" desc="Hanya Super Administrator yang dapat mengubah peran. Pendaftar menjadi Dosen melalui halaman Verifikasi.">
      <div className="divide-y">{d.users.map((u) => (
        <div key={u.user_id} className="flex items-center justify-between py-2.5 gap-3" data-testid="admin-user-row">
          <div className="min-w-0"><p className="text-sm font-medium truncate">{u.name || u.email || u.user_id}</p><p className="text-xs text-[#6B7280] truncate">{u.email}</p></div>
          <Select value={u.role} onValueChange={(v) => change(u, v)}><SelectTrigger className="w-36 bg-white" data-testid="admin-role-select"><SelectValue /></SelectTrigger>
            <SelectContent>{d.roles.map((r) => <SelectItem key={r} value={r}>{ROLE_LABEL[r] || r}</SelectItem>)}</SelectContent></Select>
        </div>
      ))}</div>
    </Card>
  );
};

const STATUS_TEXT = { noconfig: "Base URL/Model ID belum diisi", daily: "kuota harian habis", rate: "batas per menit", busy: "server sibuk", timeout: "tidak merespons", auth: "API key tidak valid", notfound: "model tidak ditemukan", paid: "kredit/berbayar", other: "gagal" };

const ProviderCard = ({ s, setS, keys, setKeys, onSave, onTest, testing }) => {
  const setP = (id, patch) => setS({ ...s, providers: s.providers.map((p) => (p.id === id ? { ...p, ...patch } : p)) });
  const st = Object.fromEntries((s.provider_status || []).map((x) => [x.id, x]));
  return (
    <Card title="Penyedia AI & Fallback Otomatis" desc="Urutan: prioritas terkecil dicoba lebih dulu. Jika terkena limit (429), kuota habis, atau gangguan, sistem pindah ke provider berikutnya, lalu kembali ke provider utama setelah jeda. Groq & OpenRouter hanya memakai model free tier (OpenRouter wajib :free); Nawaku memakai saldo berbayar Anda.">
      <div className="space-y-3">
        {s.providers.map((p) => {
          const x = st[p.id] || {};
          const badge = x.configured === false ? ["bg-gray-100 text-gray-700", STATUS_TEXT.noconfig] : !x.has_key ? ["bg-gray-100 text-gray-700", "API key belum diisi"] : x.cooling_down ? ["bg-amber-50 text-amber-800", `Jeda: ${STATUS_TEXT[x.last_error] || x.last_error}`] : x.state === "ok" ? ["bg-green-50 text-green-800", `Normal · ${x.model}`] : x.state === "error" ? ["bg-red-50 text-red-800", `Terakhir gagal: ${STATUS_TEXT[x.last_error] || x.last_error}`] : ["bg-blue-50 text-blue-800", "Siap"];
          return (
            <div key={p.id} className="rounded-lg border p-4 grid gap-3 md:grid-cols-[180px_90px_1fr_1fr_auto] items-end" data-testid={`provider-row-${p.id}`}>
              <div className="space-y-2">
                <p className="font-semibold text-sm">{{ gemini: "Google Gemini", nawaku: "Nawaku", groq: "Groq", openrouter: "OpenRouter" }[p.id]}{p.id === "gemini" ? " (utama)" : p.id === "nawaku" ? " (berbayar)" : ""}</p>
                <div className="flex items-center gap-2"><Switch checked={p.enabled} onCheckedChange={(v) => setP(p.id, { enabled: v })} data-testid={`provider-enabled-${p.id}`} /><span className="text-xs">{p.enabled ? "Aktif" : "Nonaktif"}</span></div>
                <span className={`inline-block text-[11px] px-2 py-0.5 rounded ${badge[0]}`} data-testid={`provider-status-${p.id}`}>{badge[1]}</span>
              </div>
              <Field label="Prioritas" type="number" value={p.priority} onChange={(v) => setP(p.id, { priority: v })} testid={`provider-priority-${p.id}`} />
              {p.id === "gemini" ? <p className="text-xs text-[#6B7280] md:col-span-2">Model & API Key Gemini diatur pada kartu "Integrasi Google Gemini" di atas.</p> : (
                <>
                  {p.id === "nawaku" && <div className="md:col-span-3"><Field label="Base URL (dari dashboard Nawaku)" value={p.base_url} onChange={(v) => setP(p.id, { base_url: v })} placeholder={p.has_env_base_url ? "Memakai Base URL dari environment server" : "https://…/v1"} testid="provider-baseurl-nawaku" hint="Tanpa /chat/completions. Saldo Nawaku terpakai setiap kali dipakai sebagai cadangan." /></div>}
                  <Field label={p.id === "nawaku" ? "Model ID" : "Model (free tier)"} value={p.model} onChange={(v) => setP(p.id, { model: v })} testid={`provider-model-${p.id}`} />
                  <div className="space-y-1.5"><Label className="text-xs font-semibold">API Key</Label>
                    <Input type="password" value={keys[p.id] || ""} onChange={(e) => setKeys({ ...keys, [p.id]: e.target.value })} placeholder={p.api_key_masked ? `Tersimpan: ${p.api_key_masked}` : p.has_env_key ? "Memakai kunci dari environment server" : "Masukkan API Key"} className="bg-white" data-testid={`provider-key-${p.id}`} /></div>
                </>
              )}
              <Button variant="outline" size="sm" onClick={() => onTest(p.id)} disabled={!!testing} data-testid={`provider-test-${p.id}`}>{testing === p.id ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <Plug className="w-4 h-4 mr-1" />}Uji</Button>
            </div>
          );
        })}
      </div>
      <div className="flex gap-2">
        <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={onSave} data-testid="save-providers-btn">Simpan Penyedia AI</Button>
        <Button variant="outline" onClick={() => onTest("")} disabled={!!testing} data-testid="test-fallback-btn">{testing === "auto" ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <Plug className="w-4 h-4 mr-1" />}Uji rantai otomatis</Button>
      </div>
    </Card>
  );
};

export default function AdminSettings() {
  const api = useApi();
  const me = useMe();
  const [s, setS] = useState(null);
  const [key, setKey] = useState("");
  const [ov, setOv] = useState(null);
  const [testing, setTesting] = useState(false);
  const [customModel, setCustomModel] = useState("");
  const [pkeys, setPkeys] = useState({});
  useEffect(() => {
    if (me?.role !== "super_admin") return;
    api.get("/admin/settings").then((r) => setS(r.data));
    api.get("/admin/overview").then((r) => setOv(r.data));
  }, [api, me?.role]);
  if (me?.role && me.role !== "super_admin") return <Navigate to="/" replace />;
  if (!s) return <div className="h-[60vh] grid place-items-center"><Loader2 className="w-6 h-6 animate-spin text-[#7F0020]" /></div>;

  const save = async (extra = {}) => {
    try {
      const body = { gemini_model: s.gemini_model, fallback_model: s.fallback_model || "", available_models: s.available_models, temperature: Number(s.temperature), daily_quota_per_user: Number(s.daily_quota_per_user),
        max_retries: Number(s.max_retries), sks: Object.fromEntries(Object.entries(s.sks).map(([k, v]) => [k, Number(v)])), regulations: s.regulations, ...extra };
      if (key.trim()) body.gemini_api_key = key.trim();
      body.providers = Object.fromEntries(s.providers.map((p) => [p.id, { enabled: p.enabled, priority: Number(p.priority) || 9, model: p.model, api_key: pkeys[p.id] || "", ...(p.id === "nawaku" ? { base_url: p.base_url || "" } : {}) }]));
      const { data } = await api.put("/admin/settings", body);
      setS(data); setKey(""); setPkeys({}); toast.success("Pengaturan tersimpan"); me.reload();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const test = async (provider = "gemini") => {
    setTesting(provider || "auto");
    try {
      const { data } = await api.post("/admin/test-ai", null, { params: { provider } });
      data.ok ? toast.success(`Koneksi berhasil: ${data.model}`) : toast.error(data.error);
      setS((cur) => ({ ...cur, provider_status: data.provider_status }));
    } catch (e) { toast.error(errMsg(e)); } finally { setTesting(false); }
  };
  const setReg = (i, patch) => setS({ ...s, regulations: s.regulations.map((r, n) => (n === i ? { ...r, ...patch } : r)) });

  return (
    <div className="p-4 sm:p-8 max-w-5xl mx-auto space-y-6">
      <div><h1 className="font-serif-display text-3xl font-bold">Pengaturan Sistem</h1><p className="text-sm text-[#6B7280] mt-1">Konfigurasi integrasi Gemini AI, kuota, beban SKS, dan acuan regulasi.</p></div>
      {ov && <div className="grid grid-cols-2 sm:grid-cols-5 gap-3" data-testid="admin-overview">{[["Pengguna", ov.users], ["RPS", ov.rps], ["Generasi AI", ov.ai_generations], ["Gagal AI", ov.ai_errors], ["Ekspor", ov.exports]].map(([l, v]) => <div key={l} className="bg-white rounded-xl border p-4"><p className="text-xs text-[#6B7280]">{l}</p><p className="font-serif-display text-2xl font-bold">{v}</p></div>)}</div>}
      <Card title="Integrasi Google Gemini" desc="API Key disimpan di server dan tidak pernah dikirim ke browser pengguna.">
        <div className="grid sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label className="text-xs font-semibold">API Key Gemini</Label>
            <Input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder={s.has_custom_key ? `Tersimpan: ${s.gemini_api_key_masked}` : s.has_env_key ? "Menggunakan kunci dari lingkungan server" : "Masukkan API Key"} className="bg-white" data-testid="gemini-api-key-input" />
            <p className="text-[11px] text-[#6B7280]">Status: {s.has_custom_key ? "kunci kustom aktif" : s.has_env_key ? "kunci lingkungan server aktif" : "belum ada kunci"}{s.has_custom_key && <button className="ml-2 underline text-red-700" onClick={() => save({ clear_api_key: true })} data-testid="clear-api-key-btn">hapus kunci kustom</button>}</p>
          </div>
          <div className="space-y-1.5">
            <Label className="text-xs font-semibold">Model Gemini</Label>
            <Select value={s.gemini_model} onValueChange={(v) => setS({ ...s, gemini_model: v })}><SelectTrigger className="bg-white" data-testid="gemini-model-select"><SelectValue /></SelectTrigger>
              <SelectContent>{[...new Set([s.gemini_model, ...s.available_models].filter(Boolean))].map((m) => <SelectItem key={m} value={m}>{m}</SelectItem>)}</SelectContent></Select>
            <div className="flex gap-2"><Input value={customModel} onChange={(e) => setCustomModel(e.target.value)} placeholder="Tambah nama model baru" className="bg-white text-sm" data-testid="custom-model-input" />
              <Button variant="outline" size="sm" onClick={() => { if (customModel.trim()) { setS({ ...s, available_models: [...new Set([...s.available_models, customModel.trim()])], gemini_model: customModel.trim() }); setCustomModel(""); } }} data-testid="add-model-btn">Tambah</Button></div>
          </div>
          <Field label="Model cadangan saat kuota harian habis" value={s.fallback_model} onChange={(v) => setS({ ...s, fallback_model: v })} hint="Dipakai otomatis bila model utama mencapai batas harian. Kosongkan untuk menonaktifkan." testid="fallback-model-input" />
          <Field label="Temperature (0–1)" value={s.temperature} onChange={(v) => setS({ ...s, temperature: v })} testid="temperature-input" />
          <Field label="Kuota harian per dosen (permintaan)" type="number" value={s.daily_quota_per_user} onChange={(v) => setS({ ...s, daily_quota_per_user: v })} testid="quota-input" />
          <Field label="Jumlah percobaan ulang saat gagal" type="number" value={s.max_retries} onChange={(v) => setS({ ...s, max_retries: v })} testid="retries-input" />
        </div>
        <div className="flex gap-2">
          <Button className="bg-[#7F0020] hover:bg-[#5B0017]" onClick={() => save()} data-testid="save-settings-btn">Simpan Pengaturan</Button>
          <Button variant="outline" onClick={() => test("gemini")} disabled={!!testing} data-testid="test-ai-btn">{testing === "gemini" ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <Plug className="w-4 h-4 mr-1" />}Uji Koneksi</Button>
        </div>
      </Card>
      <ProviderCard s={s} setS={setS} keys={pkeys} setKeys={setPkeys} onSave={() => save()} onTest={test} testing={testing} />
      <Card title="Konversi Beban Belajar per SKS (menit/minggu)" desc="Sesuaikan dengan ketentuan yang berlaku di perguruan tinggi Anda. Digunakan untuk kolom Alokasi Waktu (TM/PT/BM).">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[["tm", "Tatap Muka (TM)"], ["pt", "Penugasan Terstruktur (PT)"], ["bm", "Belajar Mandiri (BM)"], ["praktik", "Praktik / Praktikum"]].map(([k, l]) => <Field key={k} label={l} type="number" value={s.sks[k]} onChange={(v) => setS({ ...s, sks: { ...s.sks, [k]: v } })} testid={`sks-${k}-input`} />)}
        </div>
      </Card>
      <Card title="Acuan Regulasi" desc="Judul regulasi aktif disertakan sebagai konteks AI. AI diinstruksikan tidak menyebut nomor pasal atau mengarang ketentuan.">
        <div className="space-y-2">{s.regulations.map((r, i) => (
          <div key={r.id || i} className="flex items-center gap-2" data-testid="regulation-row">
            <Switch checked={r.active} onCheckedChange={(v) => setReg(i, { active: v })} />
            <Input value={r.title} onChange={(e) => setReg(i, { title: e.target.value })} className="bg-white text-sm" />
            <Button size="icon" variant="ghost" onClick={() => setS({ ...s, regulations: s.regulations.filter((_, n) => n !== i) })}><Trash2 className="w-4 h-4" /></Button>
          </div>
        ))}</div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => setS({ ...s, regulations: [...s.regulations, { title: "", active: true }] })} data-testid="add-regulation-btn"><Plus className="w-4 h-4 mr-1" />Tambah regulasi</Button>
          <Button size="sm" className="bg-[#7F0020]" onClick={() => save()} data-testid="save-regulations-btn">Simpan</Button>
        </div>
      </Card>
      <Users />
    </div>
  );
}
