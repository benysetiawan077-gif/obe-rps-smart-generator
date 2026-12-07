import { Link } from "react-router-dom";

const ITEMS = [
  ["Data yang disimpan", "Profil dosen, data master, dan dokumen RPS disimpan di server aplikasi dan hanya dapat diakses oleh pemilik akun serta administrator sesuai perannya."],
  ["Pemrosesan AI", "Fitur Asisten AI memproses teks permintaan (misalnya identitas mata kuliah, capaian, dan isi RPS yang sedang disusun) melalui layanan model bahasa pihak ketiga, yaitu Google Gemini, Groq, dan OpenRouter. Pemanggilan dilakukan dari server; API key tidak pernah dikirim ke browser."],
  ["Batasan", "Jangan memasukkan data pribadi mahasiswa atau informasi rahasia ke dalam permintaan AI. Seluruh hasil AI wajib diperiksa dan disunting oleh dosen sebelum digunakan."],
  ["Masuk akun", "Proses masuk menggunakan layanan autentikasi pihak ketiga dengan akun Google; aplikasi tidak menyimpan kata sandi Anda."],
];

export default function Privacy() {
  return (
    <div className="min-h-screen bg-[#FAFAF9] px-6 py-16" data-testid="privacy-page">
      <div className="max-w-3xl mx-auto">
        <Link to="/" className="text-sm text-[#7F0020] underline" data-testid="privacy-back-link">← OBE-RPS SMART GENERATOR</Link>
        <h1 className="font-serif-display text-4xl font-bold mt-6">Kebijakan Privasi</h1>
        <div className="mt-8 space-y-6">
          {ITEMS.map(([t, d]) => (
            <section key={t}><h2 className="font-semibold text-lg">{t}</h2><p className="text-sm text-[#4B5563] mt-2 leading-relaxed">{d}</p></section>
          ))}
        </div>
      </div>
    </div>
  );
}
