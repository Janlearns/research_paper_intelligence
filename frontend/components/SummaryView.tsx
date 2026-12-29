// FILE INI: menampilkan ringkasan 9 bagian, dan tombol untuk membuatnya.

"use client";

// useEffect = jalankan sesuatu setelah komponen tampil. useState = menyimpan data.
import { useEffect, useState } from "react";
import { api, ApiError, errorMessage, type Citation, type Summary } from "@/lib/api";
import { ClaimList, Interpretation } from "./ClaimList";

type Props = {
  paperId: string;
  model: string;
  active: Citation | null;
  onCite: (citation: Citation) => void;
};

// Record<string, string> = objek yang kunci dan isinya teks. Menerjemahkan judul dari
// backend.
const TITLES: Record<string, string> = {
  "Research Problem": "Masalah penelitian",
  "Research Objectives": "Tujuan penelitian",
  Methodology: "Metodologi",
  Dataset: "Dataset",
  "Experimental Setup": "Pengaturan eksperimen",
  "Main Results": "Hasil utama",
  Limitations: "Keterbatasan",
  "Research Contributions": "Kontribusi",
  "Potential Research Gaps": "Celah penelitian",
};

export function SummaryView({ paperId, model, active, onCite }: Props) {
  const [summary, setSummary] = useState<Summary | null>(null);
  // loading = sedang mengambil, idle = diam, writing = AI sedang meringkas.
  const [state, setState] = useState<"loading" | "idle" | "writing">("loading");
  const [error, setError] = useState("");

  // Jalan saat komponen muncul, dan setiap kali paperId berubah.
  useEffect(() => {
    // Penanda kalau komponen sudah ditutup sebelum jawabannya datang.
    let cancelled = false;
    api
      .summary(paperId)
      // then = kalau berhasil, catch = kalau gagal, finally = apa pun hasilnya.
      .then((result) => !cancelled && setSummary(result))
      .catch((e) => {
        // 404 artinya belum pernah diringkas, bukan kesalahan
        const missing = e instanceof ApiError && e.status === 404;
        if (!cancelled && !missing) setError(errorMessage(e));
      })
      .finally(() => !cancelled && setState("idle"));
    // Fungsi yang dikembalikan useEffect jalan saat komponen ditutup.
    return () => {
      cancelled = true;
    };
  }, [paperId]);

  // Minta backend membuat ringkasan. Bisa agak lama, karena butuh beberapa panggilan
  // LLM.
  async function write() {
    setState("writing");
    setError("");
    try {
      setSummary(await api.createSummary(paperId, model));
    } catch (e) {
      setError(errorMessage(e));
    }
    setState("idle");
  }

  // Selama masih memuat, tampilkan ini saja dan sisanya tidak dijalankan.
  if (state === "loading") return <p className="p-5 text-muted">Memuat ringkasan…</p>;

  return (
    <div className="min-h-0 flex-1 overflow-y-auto p-5">
      {!summary && <p className="text-muted">Paper ini belum diringkas.</p>}
      <button
        type="button"
        onClick={() => void write()}
        disabled={state === "writing"}
        className="mt-3 rounded-md bg-action px-4 py-2 font-semibold text-white disabled:opacity-40"
      >
        {/* Tiga kemungkinan tulisan tombol: sedang jalan, sudah ada, atau belum ada. */}
        {state === "writing" ? "Sedang meringkas…" : summary ? "Ringkas ulang" : "Buat ringkasan"}
      </button>
      {error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      )}
      {summary && (
        <>
          {/* Selalu 9 bagian, urutannya dari backend. */}
          {summary.sections.map((section) => (
            <section key={section.heading} className="mt-6">
              <h3 className="mb-2 text-lg font-semibold">
                {/* ?? = kalau tidak ada terjemahannya, pakai judul aslinya. */}
                {TITLES[section.heading] ?? section.heading}
              </h3>
              {section.claims.length > 0 ? (
                <ClaimList
                  // ...claim = salin semua isinya, lalu heading dikosongkan karena
                  // judulnya sudah tampil di atas.
                  claims={section.claims.map((claim) => ({ ...claim, heading: "" }))}
                  active={active}
                  onCite={onCite}
                />
              ) : (
                <p className="text-muted">Tidak ditemukan di paper.</p>
              )}
            </section>
          ))}
          <Interpretation text={summary.interpretation} />
          <p className="mt-3 text-xs text-muted">Ditulis {summary.model}</p>
        </>
      )}
    </div>
  );
}
