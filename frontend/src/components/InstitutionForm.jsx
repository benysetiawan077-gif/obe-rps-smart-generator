import { Field } from "@/components/editor/fields";
import { LogoField } from "@/components/editor/sections";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export const INST_TYPES = ["Universitas", "Institut", "Sekolah Tinggi", "Politeknik", "Akademi", "Akademi Komunitas"];

export const InstitutionForm = ({ value, onChange, prefix = "inst" }) => {
  const set = (k) => (v) => onChange({ ...value, [k]: v });
  return (
    <div className="grid sm:grid-cols-2 gap-4" data-testid={`${prefix}-form`}>
      <div className="sm:col-span-2"><Field label="Nama resmi perguruan tinggi *" value={value.name} onChange={set("name")} testid={`${prefix}-name`} /></div>
      <div className="space-y-1.5">
        <Label className="text-xs font-semibold text-[#374151]">Jenis perguruan tinggi</Label>
        <Select value={value.type || ""} onValueChange={set("type")}>
          <SelectTrigger className="bg-white" data-testid={`${prefix}-type`}><SelectValue placeholder="Pilih jenis" /></SelectTrigger>
          <SelectContent>{INST_TYPES.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <Field label="Website resmi" value={value.website} onChange={set("website")} placeholder="https://" testid={`${prefix}-website`} />
      <div className="sm:col-span-2"><Field label="Alamat kampus" value={value.address} onChange={set("address")} testid={`${prefix}-address`} /></div>
      <Field label="Kota/Kabupaten" value={value.city} onChange={set("city")} testid={`${prefix}-city`} />
      <Field label="Provinsi" value={value.province} onChange={set("province")} testid={`${prefix}-province`} />
      <div className="sm:col-span-2"><LogoField path={value.logo_path} onChange={set("logo_path")} /></div>
    </div>
  );
};

export const InstStatus = ({ status }) => {
  const m = { approved: ["bg-green-50 text-green-800", "Disetujui"], pending: ["bg-amber-50 text-amber-800", "Menunggu verifikasi"], rejected: ["bg-red-50 text-red-700", "Ditolak"], merged: ["bg-gray-100 text-gray-700", "Digabungkan"] }[status] || ["bg-gray-100 text-gray-700", status || "-"];
  return <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${m[0]}`} data-testid="status-badge">{m[1]}</span>;
};
