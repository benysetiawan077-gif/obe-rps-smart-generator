import axios from "axios";
import { useAuth } from "@clerk/react";
import { createContext, useContext, useMemo } from "react";

export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export function useApi() {
  const { getToken } = useAuth();
  return useMemo(() => {
    const c = axios.create({ baseURL: API });
    c.interceptors.request.use(async (cfg) => {
      const t = await getToken();
      if (t) cfg.headers.Authorization = `Bearer ${t}`;
      return cfg;
    });
    return c;
  }, [getToken]);
}

export const errMsg = (e) => {
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x.msg).join(", ");
  return e?.message || "Terjadi kesalahan";
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function waitJob(api, job, onTick) {
  for (let i = 0; i < 240; i++) {
    const { data } = await api.get(`/ai/jobs/${job.id}`);
    if (data.status === "done") return data;
    if (data.status === "error") throw new Error(data.error || "Proses AI gagal");
    onTick?.(data);
    await sleep(2500);
  }
  throw new Error("Waktu tunggu AI habis. Periksa kembali beberapa saat lagi.");
}

export async function downloadFile(api, url, fallbackName) {
  const res = await api.get(url, { responseType: "blob" });
  const cd = res.headers["content-disposition"] || "";
  const m = cd.match(/filename="?([^"]+)"?/);
  const href = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = href;
  a.download = m ? m[1] : fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 2000);
}

export const num = (v) => {
  const n = parseFloat(String(v ?? "").replace("%", "").replace(",", "."));
  return Number.isFinite(n) ? n : 0;
};

export const ROLE_LABEL = { super_admin: "Super Administrator", admin: "Administrator", dosen: "Dosen", pendaftar: "Pendaftar" };
export const isAdmin = (me) => ["super_admin", "admin"].includes(me?.role);

export const MeContext = createContext(null);
export const useMe = () => useContext(MeContext);

export const LEVELS = {
  S1: { label: "Sarjana (S1)", short: "S1", color: "bg-blue-50 text-blue-800 border-blue-200", desc: "Penguasaan konsep, pemahaman teori, penerapan pengetahuan, dan keterampilan analitis." },
  S2: { label: "Magister (S2)", short: "S2", color: "bg-purple-50 text-purple-800 border-purple-200", desc: "Pendalaman teori, analisis kritis, evaluasi, pemikiran ilmiah, dan kemampuan penelitian." },
  S3: { label: "Doktor (S3)", short: "S3", color: "bg-rose-50 text-rose-800 border-rose-200", desc: "Pengembangan ilmu, kebaruan pemikiran, penelitian orisinal, dan kontribusi ilmiah." },
};

export const SECTION_TITLES = [
  ["A", "Identitas Mata Kuliah"], ["B", "Otorisasi / Pengesahan"], ["C", "Capaian Pembelajaran"],
  ["D", "Deskripsi Singkat Mata Kuliah"], ["E", "Bahan Kajian / Materi"], ["F", "Referensi"],
  ["G", "Dosen Pengampu & Prasyarat"], ["H", "Rencana Pembelajaran Semester"], ["I", "Rancangan Penilaian / Asesmen"],
  ["J", "Rubrik Penilaian"], ["K", "Pengalaman Belajar, Media & Sumber"],
  ["M", "Ketentuan Perkuliahan"], ["N", "Pengesahan"], ["O", "Naskah Soal UTS"], ["P", "Naskah Soal UAS"],
];

export const fmtDate = (iso) => (iso ? new Date(iso).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" }) : "-");
