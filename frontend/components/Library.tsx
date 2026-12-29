// FILE INI: kolom kiri, berisi upload, daftar paper, dan daftar percakapan.
// "use client" = kode ini jalan di browser.

"use client";

// useState = menyimpan data yang mengubah tampilan.
import { useState } from "react";
import { api, errorMessage, type Paper, type Session } from "@/lib/api";

// Data dan fungsi yang dikirim dari page.tsx.
type Props = {
  papers: Paper[];
  sessions: Session[];
  selected: string[];
  sessionId: string | null;
  onSelect: (paperIds: string[]) => void;
  onOpenSession: (id: string) => void;
  // Dipanggil setelah ada perubahan, supaya daftarnya diambil ulang dari backend.
  onChanged: () => Promise<void>;
};

export function Library(props: Props) {
  // Destructuring: mengambil banyak isi props sekaligus.
  const { papers, sessions, selected, sessionId, onSelect, onOpenSession, onChanged } = props;
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  // Pembungkus: jalankan aksi, tampilkan error kalau gagal, lalu segarkan daftar.
  async function run(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
    } catch (e) {
      setError(errorMessage(e));
    }
    await onChanged();
  }

  // Setelah berhasil, paper barunya langsung dipilih.
  async function upload(file: File) {
    setUploading(true);
    await run(async () => {
      const paper = await api.uploadPaper(file);
      onSelect([paper.id]);
    });
    setUploading(false);
  }

  // Sudah dicentang = keluarkan. Belum = tambahkan. [...selected, id] = daftar baru
  // berisi semua yang lama ditambah id.
  function toggle(id: string) {
    onSelect(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id]);
  }

  return (
    <nav
      aria-label="Paper dan percakapan"
      className="border-b border-line bg-sheet p-4 lg:w-80 lg:shrink-0 lg:overflow-y-auto lg:border-b-0 lg:border-r"
    >
      {/* Kotak upload. Input file aslinya disembunyikan, yang diklik adalah label-
          nya. */}
      <h2 className="font-semibold">Paper</h2>
      <label
        htmlFor="upload"
        className="mt-3 block rounded-md border border-dashed border-muted p-3 text-center text-sm font-semibold text-action focus-within:outline-2 hover:bg-paper"
      >
        {uploading ? "Sedang membaca PDF…" : "Upload PDF"}
        <input
          id="upload"
          type="file"
          accept="application/pdf"
          disabled={uploading}
          className="sr-only"
          // files?.[0] = file pertama, kalau ada. value dikosongkan supaya file yang
          // sama bisa dipilih lagi.
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) void upload(file);
          }}
        />
      </label>
      {error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      )}

      {/* Petunjuk saat daftarnya masih kosong. */}
      {papers.length === 0 && (
        <p className="mt-3 text-sm text-muted">Belum ada paper. Upload satu PDF untuk mulai.</p>
      )}
      <ul className="mt-3 space-y-1">
        {/* Satu baris untuk satu paper. */}
        {papers.map((paper) => (
          <li key={paper.id} className="flex items-start gap-2 rounded-md p-2 hover:bg-paper">
            <input
              id={paper.id}
              type="checkbox"
              checked={selected.includes(paper.id)}
              // Paper yang gagal diproses tidak bisa dipilih.
              disabled={paper.status !== "ready"}
              onChange={() => toggle(paper.id)}
              className="mt-1 accent-action"
            />
            <label htmlFor={paper.id} className="min-w-0 flex-1 text-sm leading-snug">
              {paper.title}
              <span className="block text-muted">
                {paper.status === "ready" ? `${paper.page_count} halaman` : "Gagal diproses"}
              </span>
            </label>
            <button
              type="button"
              aria-label={`Hapus ${paper.title}`}
              className="text-sm text-muted hover:text-danger"
              onClick={() => {
                // Tanya dulu, karena menghapus tidak bisa dibatalkan.
                if (!window.confirm(`Hapus "${paper.title}"?`)) return;
                onSelect(selected.filter((x) => x !== paper.id));
                void run(() => api.deletePaper(paper.id));
              }}
            >
              Hapus
            </button>
          </li>
        ))}
      </ul>

      {/* Daftar percakapan lama. <> </> = pembungkus kosong, karena JSX harus punya
          satu induk. */}
      {sessions.length > 0 && (
        <>
          <h2 className="mt-6 font-semibold">Percakapan</h2>
          <ul className="mt-2 space-y-1">
            {sessions.map((session) => (
              <li key={session.id} className="flex items-center gap-2">
                <button
                  type="button"
                  aria-current={session.id === sessionId}
                  onClick={() => onOpenSession(session.id)}
                  className="min-w-0 flex-1 truncate rounded-md p-2 text-left text-sm hover:bg-paper aria-[current=true]:bg-paper aria-[current=true]:font-semibold"
                >
                  {session.title}
                </button>
                <button
                  type="button"
                  aria-label={`Hapus percakapan ${session.title}`}
                  className="pr-2 text-sm text-muted hover:text-danger"
                  onClick={() => {
                    // Kalau yang dihapus sedang dibuka, mulai percakapan baru.
                    if (session.id === sessionId) onSelect(selected);
                    void run(() => api.deleteSession(session.id));
                  }}
                >
                  Hapus
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </nav>
  );
}
