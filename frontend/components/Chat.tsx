// FILE INI: tanya jawab, dari menulis pertanyaan sampai menampilkan jawaban.
// ALUR: kirim -> buat session kalau belum ada -> tunggu jawaban -> tambahkan ke layar.

"use client";

// useState = menyimpan data yang mengubah tampilan.
import { useState } from "react";
import { api, errorMessage, type Citation, type Message } from "@/lib/api";
import { ClaimList, Interpretation } from "./ClaimList";

type Props = {
  paperIds: string[];
  sessionId: string | null;
  initialMessages: Message[];
  model: string;
  active: Citation | null;
  onCite: (citation: Citation) => void;
  onSessionCreated: (id: string) => void;
  onAnswered: () => void;
};

// Contoh pertanyaan yang tinggal diklik.
const EXAMPLES = [
  "Dataset apa yang dipakai?",
  "Apa hasil utamanya?",
  "Apa keterbatasan penelitian ini?",
];

// Contoh khusus kalau paper yang dipilih lebih dari satu.
const MULTI_PAPER_EXAMPLES = [
  "Bandingkan metodologinya",
  "Bandingkan dataset dan hasilnya",
  "Apa persamaan dan perbedaannya?",
];

export function Chat(props: Props) {
  const { paperIds, initialMessages, model, active, onCite } = props;
  // Isi awal diambil dari props. Kosong berarti percakapan baru.
  const [sessionId, setSessionId] = useState(props.sessionId);
  const [messages, setMessages] = useState(initialMessages);
  const [question, setQuestion] = useState("");
  // Pertanyaan yang sedang ditunggu jawabannya. Kosong = tidak ada yang ditunggu.
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");

  // Fungsi utama komponen ini.
  async function send(text: string) {
    // trim() = buang spasi di awal dan akhir, sama seperti strip() di Python.
    const trimmed = text.trim();
    // || = atau. Terlalu pendek, atau masih menunggu jawaban: jangan kirim.
    if (trimmed.length < 2 || pending) return;
    setPending(trimmed);
    setQuestion("");
    setError("");
    try {
      // let = variabel yang boleh diisi ulang.
      let id = sessionId;
      if (!id) {
        // Session baru dibuat saat pertanyaan pertama, supaya tidak ada percakapan
        // kosong.
        id = (await api.createSession(paperIds)).id;
        setSessionId(id);
        props.onSessionCreated(id);
      }
      const reply = await api.ask(id, trimmed, model);
      // Backend hanya mengirim jawabannya, jadi pertanyaannya kita buat sendiri. ID
      // dibuat minus supaya tidak sama dengan ID asli.
      const asked: Message = { id: -reply.id, role: "user", text: trimmed, answer: null };
      // ...current = semua pesan lama, lalu ditambah dua pesan baru.
      setMessages((current) => [...current, asked, reply]);
    } catch (e) {
      setError(errorMessage(e));
      setQuestion(trimmed); // kembalikan supaya tidak perlu mengetik ulang
    }
    setPending("");
    props.onAnswered();
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-5" aria-live="polite">
        {/* Layar awal, sebelum ada pertanyaan. */}
        {messages.length === 0 && !pending && (
          <div>
            <p className="text-muted">Tanya apa saja soal paper yang kamu pilih.</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {(paperIds.length > 1 ? MULTI_PAPER_EXAMPLES : EXAMPLES).map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => void send(example)}
                  className="rounded-full border border-line bg-sheet px-3 py-1.5 text-sm hover:border-action"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}
        {/* Pesan pengguna jadi judul, jawaban AI jadi daftar fakta. */}
        {messages.map((message) =>
          message.role === "user" ? (
            <Question key={message.id} text={message.text} />
          ) : (
            <article key={message.id}>
              {/* Tidak ditemukan = cukup tampilkan kalimatnya, tanpa daftar. */}
              {message.answer?.found ? (
                <>
                  <ClaimList claims={message.answer.claims} active={active} onCite={onCite} />
                  <Interpretation text={message.answer.interpretation} />
                  <p className="mt-2 text-xs text-muted">Dijawab {message.answer.model}</p>
                </>
              ) : (
                <p>{message.text}</p>
              )}
            </article>
          ),
        )}
        {/* Selama menunggu, pertanyaannya sudah tampil bersama keterangan. */}
        {pending && (
          <>
            <Question text={pending} />
            <p className="text-muted">Tim agent sedang mencari dan memeriksa jawabannya…</p>
          </>
        )}
      </div>

      <form
        className="border-t border-line bg-sheet p-4"
        // preventDefault = cegah browser memuat ulang halaman saat form dikirim.
        // Memakai form membuat tombol Enter otomatis berfungsi.
        onSubmit={(e) => {
          e.preventDefault();
          void send(question);
        }}
      >
        {error && (
          <p role="alert" className="mb-2 text-sm text-danger">
            {error}
          </p>
        )}
        <div className="flex gap-2">
          <input
            aria-label="Pertanyaan"
            value={question}
            maxLength={1000}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Tulis pertanyaan"
            className="min-w-0 flex-1 rounded-md border border-line px-3 py-2"
          />
          <button
            type="submit"
            // Tombol mati selama menunggu atau kalau pertanyaannya terlalu pendek.
            disabled={pending !== "" || question.trim().length < 2}
            className="rounded-md bg-action px-4 py-2 font-semibold text-white disabled:opacity-40"
          >
            Kirim
          </button>
        </div>
      </form>
    </div>
  );
}

// Komponen kecil untuk menampilkan pertanyaan.
function Question({ text }: { text: string }) {
  return <h3 className="max-w-[60ch] text-lg font-semibold leading-snug">{text}</h3>;
}
