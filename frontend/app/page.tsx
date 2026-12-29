// FILE INI: halaman utama. Menyimpan semua data penting, lalu membagikannya ke
// komponen.
// ALUR: halaman dibuka -> ambil data dari backend -> simpan di state -> tampilan
// digambar.
// ISTILAH: state = data yang kalau berubah, tampilannya ikut digambar ulang.
// "use client" di bawah artinya kode ini jalan di browser. Wajib kalau memakai
// useState.

"use client";

// react: library untuk membuat tampilan dari potongan kecil yang disebut komponen.
// useState = menyimpan state. useEffect = menjalankan sesuatu setelah tampil.
// useCallback = menyimpan fungsi supaya tidak dibuat ulang terus.
import { useCallback, useEffect, useState } from "react";
// "@/" = singkatan untuk folder paling luar frontend.
import { Chat } from "@/components/Chat";
import { Library } from "@/components/Library";
import { SourcePanel } from "@/components/SourcePanel";
import { SummaryView } from "@/components/SummaryView";
import {
  api,
  errorMessage,
  type Citation,
  type Message,
  type ModelInfo,
  type Paper,
  type Session,
} from "@/lib/api";

// type = menentukan bentuk data. "string | null" = teks atau kosong.
type OpenChat = { key: number; sessionId: string | null; messages: Message[] };

// Komponen = fungsi yang mengembalikan tampilan. Namanya wajib diawali huruf besar.
export default function Home() {
  // useState mengembalikan dua hal: nilainya, dan fungsi untuk mengubahnya.
  // Jangan mengubah papers langsung, selalu lewat setPapers.
  const [papers, setPapers] = useState<Paper[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [models, setModels] = useState<ModelInfo[]>([]);
  // Teks kosong = otomatis, biar gateway yang memilih.
  const [model, setModel] = useState("");
  // ID paper yang sedang dicentang.
  const [selected, setSelected] = useState<string[]>([]);
  const [tab, setTab] = useState<"chat" | "summary">("chat");
  const [chat, setChat] = useState<OpenChat>({ key: 0, sessionId: null, messages: [] });
  const [citation, setCitation] = useState<Citation | null>(null);
  const [error, setError] = useState("");

  // async = fungsi yang boleh menunggu. await = tunggu sampai selesai.
  const refresh = useCallback(async () => {
    try {
      // Promise.all = jalankan ketiganya bersamaan, jadi lebih cepat daripada satu per
      // satu.
      const [p, s, m] = await Promise.all([api.papers(), api.sessions(), api.models()]);
      setPapers(p);
      setSessions(s);
      setModels(m);
      setError("");
    } catch (e) {
      // catch = sama seperti except di Python.
      setError(errorMessage(e));
    }
  }, []);

  // Jalan sekali saat halaman pertama kali muncul. [refresh] di bawah = daftar yang
  // dipantau.
  // "void" = sengaja tidak menunggu hasilnya.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data awal dari API
    void refresh();
  }, [refresh]);

  // Key baru membuat komponen Chat mulai dari nol, jadi pesan lama tidak tertinggal
  // Dipakai untuk percakapan baru dan juga membuka yang lama.
  function openChat(sessionId: string | null, messages: Message[]) {
    // (current) => ... = hitung nilai baru dari nilai sebelumnya.
    setChat((current) => ({ key: current.key + 1, sessionId, messages }));
    setCitation(null);
  }

  // Mengganti pilihan paper selalu memulai percakapan baru, supaya konteksnya tidak
  // tercampur.
  function selectPapers(ids: string[]) {
    setSelected(ids);
    openChat(null, []);
  }

  // Membuka percakapan lama beserta paper yang dipakainya.
  async function openSession(id: string) {
    try {
      const session = await api.session(id);
      // filter = sisakan yang memenuhi syarat. some = apakah ada minimal satu yang
      // cocok.
      // Paper yang sudah dihapus jadi tidak ikut terpilih.
      setSelected(session.paper_ids.filter((x) => papers.some((p) => p.id === x)));
      openChat(id, session.messages);
      setTab("chat");
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  // Dihitung dari state lain, jadi tidak perlu dijadikan state sendiri.
  const chosen = papers.filter((paper) => selected.includes(paper.id));

  // Mulai dari sini tampilannya. Ini JSX: bentuknya mirip HTML, tapi className
  // menggantikan class.
  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      {/* Bagian atas: judul dan pilihan model. */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-sheet px-5 py-3">
        <h1 className="text-lg font-bold">Research Paper Summarizer</h1>
        <label className="flex items-center gap-2 text-sm">
          Model
          <select
            // Nilai diambil dari state, dan setiap perubahan ditulis balik ke state.
            value={model}
            onChange={(e) => setModel(e.target.value)}
            className="max-w-56 rounded-md border border-line bg-sheet px-2 py-1"
          >
            <option value="">Otomatis</option>
            {/* map = ubah setiap data menjadi tampilan. key wajib unik supaya React
                bisa membedakannya. */}
            {models.map((m) => (
              <option key={m.id} value={m.id}>
                {m.id}
                {m.available ? "" : " (istirahat)"}
              </option>
            ))}
          </select>
        </label>
      </header>
      {/* Pola "syarat && tampilan" = tampilkan hanya kalau syaratnya benar. */}
      {error && (
        <p role="alert" className="border-b border-line bg-sheet px-5 py-2 text-sm text-danger">
          {error}
        </p>
      )}

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        {/* Komponen dipakai seperti tag HTML. Data dikirim lewat props
            (nama={nilai}). */}
        <Library
          papers={papers}
          sessions={sessions}
          selected={selected}
          sessionId={chat.sessionId}
          onSelect={selectPapers}
          onOpenSession={(id) => void openSession(id)}
          onChanged={refresh}
        />

        {/* Bagian tengah: tanya jawab atau ringkasan. */}
        <main className="flex min-h-0 min-w-0 flex-1 flex-col">
          {/* Pola "syarat ? A : B" = kalau benar tampilkan A, kalau salah tampilkan
              B. */}
          {chosen.length === 0 ? (
            <p className="p-5 text-muted">Pilih satu atau beberapa paper di daftar.</p>
          ) : (
            <>
              <div className="border-b border-line px-5 pt-4">
                <h2 className="text-xl font-bold leading-snug text-balance">
                  {chosen.length === 1 ? chosen[0].title : `${chosen.length} paper dipilih`}
                </h2>
                <div className="mt-3 flex gap-5">
                  <TabButton active={tab === "chat"} onClick={() => setTab("chat")}>
                    Tanya jawab
                  </TabButton>
                  <TabButton active={tab === "summary"} onClick={() => setTab("summary")}>
                    Ringkasan
                  </TabButton>
                </div>
              </div>
              {/* Chat disembunyikan, bukan dihapus, supaya jawaban yang sedang
                  ditunggu tidak hilang saat pindah tab. */}
              <div className={tab === "chat" ? "contents" : "hidden"}>
                <Chat
                  key={chat.key}
                  paperIds={chosen.map((paper) => paper.id)}
                  sessionId={chat.sessionId}
                  initialMessages={chat.messages}
                  model={model}
                  active={citation}
                  onCite={setCitation}
                  onSessionCreated={(id) => setChat((c) => ({ ...c, sessionId: id }))}
                  onAnswered={() => void refresh()}
                />
              </div>
              {/* Ringkasan hanya untuk satu paper. */}
              {tab === "summary" &&
                (chosen.length === 1 ? (
                  <SummaryView
                    key={chosen[0].id}
                    paperId={chosen[0].id}
                    model={model}
                    active={citation}
                    onCite={setCitation}
                  />
                ) : (
                  <p className="p-5 text-muted">Pilih satu paper saja untuk melihat ringkasannya.</p>
                ))}
            </>
          )}
        </main>

        {/* Panel sumber muncul setelah tanda halaman diklik. */}
        {citation && <SourcePanel citation={citation} onClose={() => setCitation(null)} />}
      </div>
    </div>
  );
}

// React.ReactNode = apa pun yang bisa ditampilkan: teks, tag, atau komponen.
type TabProps = { active: boolean; onClick: () => void; children: React.ReactNode };

// Komponen kecil yang hanya dipakai di file ini, jadi tidak perlu file sendiri.
function TabButton({ active, onClick, children }: TabProps) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className="border-b-2 border-transparent pb-2 font-semibold text-muted aria-pressed:border-action aria-pressed:text-ink"
    >
      {children}
    </button>
  );
}
