// FILE INI: panel yang menampilkan kutipan asli saat tanda halaman diklik.

import { api, type Citation } from "@/lib/api";

// onClose = fungsi yang dipanggil saat tombol Tutup diklik.
type Props = { citation: Citation; onClose: () => void };

export function SourcePanel({ citation, onClose }: Props) {
  return (
    <aside
      aria-label="Sumber"
      // Di HP: panel menempel di bawah layar. Class berawalan "lg:" berlaku di layar
      // lebar, di mana panelnya menjadi kolom kanan.
      className="fixed inset-x-0 bottom-0 z-10 max-h-[60vh] overflow-y-auto border-t border-line bg-sheet p-5 shadow-lg lg:static lg:max-h-none lg:w-96 lg:shrink-0 lg:border-l lg:border-t-0 lg:shadow-none"
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="font-semibold leading-snug">{citation.paper_title}</h2>
        <button type="button" onClick={onClose} className="text-sm text-muted hover:text-ink">
          Tutup
        </button>
      </div>
      <p className="mt-2 text-sm text-muted">
        Halaman {citation.page}
        {/* Nama section disembunyikan kalau tidak berhasil ditebak. */}
        {citation.section !== "Unknown" && `, ${citation.section}`}
      </p>
      <a
        href={api.pdfUrl(citation.paper_id, citation.page)}
        // Buka di tab baru. rel="noreferrer" = jangan beri tahu alamat asal ke halaman
        // tujuan.
        target="_blank"
        rel="noreferrer"
        className="mt-3 inline-block text-sm font-semibold text-action underline underline-offset-4"
      >
        Buka PDF di halaman {citation.page}
      </a>
      <p className="mt-4 break-words border-t border-line pt-4 text-sm leading-relaxed">
        {citation.text}
      </p>
    </aside>
  );
}
