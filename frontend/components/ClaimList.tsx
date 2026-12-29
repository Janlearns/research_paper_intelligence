// FILE INI: menampilkan daftar fakta beserta tombol halamannya.
// Dipakai di dua tempat: tanya jawab dan ringkasan.

// "import type" = hanya tipenya yang dipakai.
import type { Citation, Claim } from "@/lib/api";

// Props = data yang wajib dikirim oleh komponen yang memakai ini.
type Props = {
  claims: Claim[];
  active: Citation | null;
  // Tipe fungsi: menerima Citation, tidak mengembalikan apa-apa (void).
  onCite: (citation: Citation) => void;
};

// { claims, active, onCite } = langsung mengambil isi props satu per satu.
export function ClaimList({ claims, active, onCite }: Props) {
  // flatMap = map lalu disatukan jadi satu daftar. Set = kumpulan tanpa duplikat.
  // Kalau papernya lebih dari satu, nama paper ikut ditulis di tombol.
  const manyPapers = new Set(claims.flatMap((c) => c.citations.map((s) => s.paper_id))).size > 1;

  return (
    <ul className="space-y-3">
      {/* i = nomor urut, dimulai dari 0. */}
      {claims.map((claim, i) => (
        <li key={i} className="max-w-[68ch] leading-relaxed">
          {/* Label hanya tampil kalau ada isinya. */}
          {claim.heading && <strong className="font-semibold">{claim.heading}: </strong>}
          {claim.text}{" "}
          {/* Satu tombol untuk satu sumber. */}
          {claim.citations.map((citation) => (
            <button
              key={citation.chunk_id}
              type="button"
              onClick={() => onCite(citation)}
              // aria-... = keterangan untuk pembaca layar. Dipakai juga untuk memberi
              // warna tombol aktif.
              aria-pressed={active?.chunk_id === citation.chunk_id}
              title={`${citation.paper_title}, ${citation.section}`}
              className="mr-1 inline-block max-w-full truncate rounded-sm bg-marker/50 px-1.5 align-bottom text-sm hover:bg-marker aria-pressed:bg-marker aria-pressed:font-semibold"
            >
              {/* slice(0, 22) = ambil 22 huruf pertama. */}
              {manyPapers && `${citation.paper_title.slice(0, 22)}… `}hal. {citation.page}
            </button>
          ))}
        </li>
      ))}
    </ul>
  );
}

// Kotak pendapat AI. Tampilannya sengaja beda supaya tidak dikira isi paper.
export function Interpretation({ text }: { text: string }) {
  // return null = jangan tampilkan apa-apa.
  if (!text) return null;
  return (
    <div className="mt-4 max-w-[68ch] rounded-md border border-dashed border-line p-3 text-muted">
      <p className="text-sm font-semibold">Interpretasi AI, bukan isi paper</p>
      <p className="mt-1 whitespace-pre-line leading-relaxed">{text}</p>
    </div>
  );
}
