import { Link } from "react-router-dom";
import { ArrowRight, ClipboardCheck, FileSpreadsheet, Layers, ScrollText, Sparkles, Target } from "lucide-react";

const FEATURES = [
  { icon: Layers, t: "Struktur A–P sesuai template", d: "Identitas hingga naskah soal UTS/UAS mengikuti template RPS resmi Anda." },
  { icon: Target, t: "Keselarasan OBE", d: "Profil Lulusan → CPL → CPMK → Sub-CPMK → aktivitas → penilaian dalam satu alur." },
  { icon: Sparkles, t: "AI RPS Assistant", d: "Rumuskan CPMK, rencana 16 pertemuan, rubrik, dan soal sesuai jenjang S1/S2/S3." },
  { icon: ClipboardCheck, t: "Pemeriksaan kualitas", d: "Cek konsistensi bobot 100%, pemetaan, dan kualitas rumusan secara otomatis." },
  { icon: ScrollText, t: "Ekspor Word & PDF", d: "Dokumen yang dapat diedit, rapi, dengan tabel panjang yang tetap utuh." },
  { icon: FileSpreadsheet, t: "Arsip & duplikasi", d: "Simpan, gandakan RPS semester lalu, dan pulihkan riwayat perubahan." },
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-white">
      <header className="relative grain bg-[#7F0020] text-white overflow-hidden">
        <div className="max-w-6xl mx-auto px-6 py-5 flex items-center justify-between relative">
          <div className="font-serif-display font-bold">OBE-RPS <span className="text-[#D4AF37]">Smart Generator</span></div>
          <Link to="/sign-in" data-testid="login-google-btn" className="rounded-full bg-[#D4AF37] text-[#5B0017] px-5 py-2 text-sm font-semibold hover:bg-[#F3E5AB] transition-colors">Masuk</Link>
        </div>
        <div className="max-w-6xl mx-auto px-6 pt-12 pb-24 grid lg:grid-cols-12 gap-10 relative">
          <div className="lg:col-span-7 fade-up">
            <p className="uppercase tracking-[0.2em] text-xs text-[#F3E5AB]">Outcome-Based Education · S1 · S2 · S3</p>
            <h1 className="font-serif-display text-4xl sm:text-5xl lg:text-6xl font-bold leading-[1.1] mt-4">Rencana Pembelajaran Semester yang lengkap, terukur, dan siap disahkan.</h1>
            <p className="mt-6 text-white/85 text-base max-w-xl">Aplikasi cerdas bagi dosen untuk menyusun, mengembangkan, dan mengevaluasi RPS beserta perangkat penilaian dan naskah soal UTS/UAS.</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/sign-in" data-testid="hero-start-btn" className="inline-flex items-center gap-2 rounded-full bg-white text-[#7F0020] px-6 py-3 font-semibold hover:bg-[#FEFCE8] transition-colors">Mulai Menyusun RPS <ArrowRight className="w-4 h-4" /></Link>
            </div>
          </div>
          <div className="lg:col-span-5 hidden lg:block">
            <div className="bg-white text-[#1A1A1A] rounded-lg shadow-2xl p-5 rotate-1 font-serif text-[11px]">
              <div className="grid grid-cols-[60px_1fr] border border-gray-500">
                <div className="bg-[#E9EDF3] grid place-items-center font-bold border-r border-gray-500">LOGO</div>
                <div className="bg-[#D9D9D9] text-center font-bold py-2">UNIVERSITAS · FAKULTAS<br />RENCANA PEMBELAJARAN SEMESTER</div>
              </div>
              <div className="text-[#7F0020] font-bold mt-3">H. RENCANA PEMBELAJARAN SEMESTER</div>
              <div className="grid grid-cols-5 border border-gray-500 mt-1">
                {["Mg", "Sub-CPMK", "Materi", "Metode", "Bobot"].map((h) => <div key={h} className="bg-[#D9D9D9] font-bold p-1 border-r border-gray-500">{h}</div>)}
                {[1, 2, 3].flatMap((n) => [n, "Menganalisis…", "Konsep…", "PBL", "5"].map((v, k) => <div key={`${n}-${k}`} className="p-1 border-t border-r border-gray-400">{v}</div>))}
              </div>
            </div>
          </div>
        </div>
      </header>
      <section className="max-w-6xl mx-auto px-6 py-20">
        <h2 className="font-serif-display text-2xl text-[#7F0020] font-bold">Dirancang untuk produktivitas dosen</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6 mt-10">
          {FEATURES.map((f, n) => (
            <div key={f.t} className="fade-up rounded-xl border border-[#E5E7EB] p-6 hover:border-[#D4AF37] transition-colors" style={{ animationDelay: `${n * 60}ms` }}>
              <f.icon className="w-6 h-6 text-[#7F0020]" />
              <h3 className="font-semibold mt-4">{f.t}</h3>
              <p className="text-sm text-[#6B7280] mt-2 leading-relaxed">{f.d}</p>
            </div>
          ))}
        </div>
      </section>
      <footer className="border-t py-8 text-center text-xs text-[#6B7280]">OBE-RPS Smart Generator · Seluruh hasil AI dapat diperiksa dan disunting oleh dosen. · <Link to="/privasi" className="underline" data-testid="privacy-link">Kebijakan Privasi</Link></footer>
    </div>
  );
}
