# Research Paper Summarizer

Multi-agent RAG untuk memahami research paper. Upload PDF, lalu minta ringkasan, ajukan pertanyaan, atau bandingkan beberapa paper. Setiap klaim menunjuk halaman dan section asalnya.

<!-- Ganti dengan screenshot aplikasimu -->
<!-- ![Tampilan aplikasi](docs/screenshot.png) -->

## Yang bisa dilakukan

- Ringkasan 9 bagian, dari masalah penelitian sampai celah penelitian
- Tanya jawab yang mengingat percakapan sebelumnya
- Perbandingan sampai 4 paper sekaligus
- Klik nomor halaman untuk melihat teks sumber dan membuka PDF-nya
- Pindah provider dan model LLM otomatis saat kena limit

## Arsitektur

```mermaid
flowchart TB
    UI[Next.js] --> API[FastAPI]
    API --> S[Supervisor]
    S --> R[Research agent]
    S --> M[Summary agent]
    S --> C[Comparison agent]
    R & M & C --> V[Verifier]
    V -- semua klaim ditolak, maksimal 1 kali --> S
    V --> A[Jawaban dengan citation]
    R & M & C -. cari chunk .-> DB[(ChromaDB + MySQL)]
    S & R & M & C & V -. LLM .-> G[LLM gateway]
    G --> P1[Groq] & P2[OpenRouter] & P3[Gemini] & P4[Mistral]
```

Keputusan yang membentuk project ini:

- **LLM tidak pernah menulis nomor halaman.** LLM hanya memilih nomor sumber, lalu kode mengambil halamannya dari database.
- **Dua ukuran chunk.** Pencarian memakai potongan 200 token karena model embedding hanya membaca 256 token. LLM membaca induknya, maksimal 500 token.
- **Verifier terpisah dari penulis jawaban.** Klaim yang tidak didukung kutipannya dibuang.
- **Gateway mengingat provider yang kena limit** sesuai header `retry-after`, jadi tidak dicoba terus.

## Teknologi

Python 3.12, FastAPI, LangGraph, LangChain, PyMuPDF, Sentence Transformers, ChromaDB, SQLAlchemy, MySQL, Next.js, TypeScript, Tailwind CSS.

## Menjalankan dengan Docker

1. Salin `backend/.env.example` jadi `backend/.env`, lalu isi minimal satu API key LLM.
2. Salin `.env.example` jadi `.env`, lalu isi `DB_PASSWORD` dengan huruf dan angka saja.
3. Jalankan `docker compose up --build`.
4. Buka http://localhost:3000 (atau port di `FRONTEND_PORT` kalau kamu mengubahnya). Dokumentasi API ada di http://localhost:8000/docs.

## Menjalankan untuk development

Butuh [uv](https://docs.astral.sh/uv/), Node.js 22, dan MySQL (misalnya dari Laragon) dengan database `paper_summarizer`.

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev
```

## Pengujian dan evaluasi

```bash
cd backend
uv run pytest
uv run python -m eval.run            # kualitas pencarian
uv run python -m eval.run --answers  # kualitas jawaban, memakai LLM
```

| Metrik | Hasil |
|---|---|
| Hit@5 | isi dari hasilmu |
| MRR | isi dari hasilmu |
| Citation benar | isi dari hasilmu |
| Faithfulness | isi dari hasilmu |
| Menolak menjawab saat informasinya tidak ada | isi dari hasilmu |

Diukur pada 13 pertanyaan dari 2 paper, jadi angkanya belum mewakili semua jenis paper.

## Keterbatasan

- PDF hasil scan ditolak karena belum ada OCR. Tabel, rumus, dan gambar belum dipahami dengan baik.
- Deteksi section memakai aturan, jadi judul yang tidak umum bisa salah.
- Pencarian paling baik untuk paper berbahasa Inggris.
- Verifier juga LLM, jadi bisa salah menilai.
- Tidak ada login. Tiap pengunjung dikenali lewat cookie, jadi datanya terpisah, tapi hilang aksesnya kalau cookie dihapus.
- Batas pemakaian harian dihitung di memori, jadi kembali nol saat server restart.
- Cara membukanya ke internet ada di [HOSTING.md](HOSTING.md). `docker-compose.yml` saja hanya untuk komputer sendiri.
- Database yang dibuat sebelum ada guest session perlu `backend/migrations/001_guest_session.sql`, dijalankan satu kali.

## Rencana berikutnya

OCR, ekstraksi tabel, reranker, login, dan migrasi database dengan Alembic.
