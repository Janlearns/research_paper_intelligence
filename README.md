# Research Paper Summarizer

Multi-agent RAG untuk memahami research paper. Upload PDF, lalu minta ringkasan, ajukan pertanyaan, atau bandingkan beberapa paper. Setiap klaim menunjuk halaman dan section asalnya.

![Jawaban dengan nomor halaman, dan teks sumbernya di panel kanan](docs/tanya-jawab.png)

**Belum ada demo online.** Alasannya ada di [bagian ini](#kenapa-belum-ada-demo-online), dan aplikasinya bisa [dijalankan di komputermu](#menjalankan-dengan-docker). Penjelasan kodenya ada di [slide PowerPoint](docs/penjelasan-kode.pptx).

**Punya saran?** Tulis di [Issues](https://github.com/Janlearns/research_paper_intelligence/issues). Pertanyaan yang ingin saya diskusikan ada di [bagian akhir](#saya-butuh-saranmu).

## Masalah yang ingin diselesaikan

- **Paper panjang dan padat.** Untuk menemukan satu angka atau metode, pembaca sering harus menelusuri belasan halaman.
- **AI bisa salah dengan yakin.** Jawabannya terdengar meyakinkan, dan nomor halaman yang ditulisnya juga bisa dikarang.
- **Sumbernya sulit dicek.** Tanpa halaman yang jelas, pembaca harus mencari sendiri di PDF untuk memastikan jawabannya.
- **Membandingkan paper itu repot.** Metode, data, dan hasil tersebar di bagian yang berbeda di setiap paper.

Pertanyaan utamanya: bagaimana memakai AI untuk memahami paper, tanpa kehilangan kemampuan memeriksa sumbernya?

## Tujuan

| Tujuan | Cara mencapainya |
|---|---|
| Mempercepat memahami paper | Ringkasan 9 bagian, dan tanya jawab yang mengingat percakapan |
| Setiap klaim bisa dicek | Tombol halaman membuka teks sumber dan PDF-nya |
| Mengurangi jawaban karangan | Nomor halaman diambil kode dari database, dan klaim diperiksa verifier |
| Memudahkan perbandingan | Sampai 4 paper sekaligus, dengan sumber dari tiap paper |
| Tetap jalan dengan AI gratis | Pindah provider otomatis saat kena batas pemakaian |

Aplikasi ini ditujukan untuk mahasiswa, peneliti, dan siapa saja yang perlu memahami paper. Project ini juga portofolio saya untuk belajar membangun aplikasi AI utuh: RAG, multi-agent, API, tampilan, test, dan Docker.

## Yang bisa dilakukan

- Ringkasan 9 bagian, dari masalah penelitian sampai celah penelitian
- Tanya jawab yang mengingat percakapan sebelumnya
- Perbandingan sampai 4 paper sekaligus
- Klik nomor halaman untuk melihat teks sumber dan membuka PDF-nya
- Pindah provider dan model LLM otomatis saat kena limit
- Data tiap pengunjung terpisah tanpa login, dengan batas pemakaian harian

![Perbandingan dua paper, dengan sumber dari masing-masing paper](docs/perbandingan.png)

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
- **Pilihan LLM tetap diperiksa kode.** Misalnya, agent perbandingan tidak dipakai kalau paper-nya cuma satu.
- **Gateway mengingat provider yang kena limit** sesuai header `retry-after`, jadi tidak dicoba terus.
- **Pengunjung dikenali lewat cookie acak.** Database hanya menyimpan hash-nya, dan data milik orang lain dijawab 404.

## Isi folder

| Folder | Tugasnya |
|---|---|
| `backend/app/api` | Endpoint, pemilik data, dan batas pemakaian |
| `backend/app/pdf` | Membaca PDF, mengenali section, dan memotong teks |
| `backend/app/retrieval` | Embedding dan pencarian |
| `backend/app/agents` | Supervisor, tiga agent penulis, dan verifier |
| `backend/app/rag` | Prompt, bentuk jawaban, dan citation |
| `backend/app/llm` | Daftar provider dan perpindahan otomatis |
| `backend/app/memory` | Riwayat percakapan |
| `backend/eval` | Mengukur kualitas pencarian dan jawaban |
| `frontend` | Tampilan Next.js |

## Teknologi

Python 3.12, FastAPI, LangGraph, LangChain, PyMuPDF, Sentence Transformers, ChromaDB, SQLAlchemy, MySQL, Next.js, TypeScript, Tailwind CSS.

## Menjalankan dengan Docker

Butuh Docker Desktop, sekitar 25 GB ruang disk, dan minimal satu API key dari [Groq](https://console.groq.com/keys), [OpenRouter](https://openrouter.ai/keys), [Gemini](https://aistudio.google.com/apikey), atau [Mistral](https://console.mistral.ai).

1. Salin `backend/.env.example` jadi `backend/.env`, lalu isi minimal satu API key LLM.
2. Salin `.env.example` jadi `.env`, lalu isi `DB_PASSWORD` dengan huruf dan angka saja.
3. Jalankan `docker compose up --build`. Yang pertama lama, karena mengunduh beberapa GB.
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
| Test backend | 76 lolos |
| Hit@5, halaman benar masuk 5 hasil teratas | 10 dari 10 |
| MRR, 1 berarti selalu di urutan pertama | 0,817 |
| Kualitas jawaban (citation, faithfulness) | belum diukur |

Pencarian diukur dari 2 paper berbahasa Inggris dan 10 pertanyaan yang punya jawaban, jadi angkanya belum mewakili semua jenis paper.

## Kenapa belum ada demo online

Aplikasinya terlalu berat untuk kebanyakan hosting gratis:

- Image backend-nya 20,8 GB, terutama karena PyTorch dan pustaka GPU.
- Backend memakai RAM sekitar 800 MB.
- Database MySQL dan file PDF harus tersimpan permanen.
- Kuota API gratis dipakai bersama semua pengunjung, jadi cepat habis.

| Tempat | Biaya | Kendalanya |
|---|---|---|
| Vercel | Gratis | Fungsi Python maksimal 500 MB, jadi hanya cocok untuk frontend |
| Streamlit Cloud | Gratis | Hanya untuk aplikasi Streamlit |
| Render | Gratis | RAM 512 MB, dan server tidur setelah 15 menit sepi |
| Hugging Face Spaces | Sekitar $9 per bulan | Aplikasi Docker perlu langganan PRO |
| Oracle Cloud | Gratis | Paling cocok, tapi perlu kartu, dan server yang sepi bisa diambil kembali |

Dicek Desember 2026 dan bisa berubah. Konfigurasi server dengan HTTPS sudah siap di [HOSTING.md](HOSTING.md), tapi baru diuji di komputer lokal.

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

PyTorch versi CPU supaya image lebih kecil, OCR, ekstraksi tabel, reranker, dan evaluasi dengan lebih banyak paper.

## Saya butuh saranmu

Saya masih belajar, jadi kritik juga saya terima. Jawab satu saja sudah sangat membantu:

1. **Hosting:** ada tempat gratis atau murah yang cocok untuk aplikasi seperti ini?
2. **Ukuran:** lebih baik PyTorch versi CPU, ONNX, atau API embedding?
3. **Pencarian:** perlu reranker atau hybrid search, atau 5 hasil teratas sudah cukup?
4. **Kode:** bagian mana yang terlalu rumit, kurang aman, atau sulit dibaca?

Tulis di [GitHub Issues](https://github.com/Janlearns/research_paper_intelligence/issues). Terima kasih!

## Catatan

Project ini dibangun dengan mengikuti kode acuan dan bantuan AI, lalu diuji, diperbaiki, dan dikembangkan lagi. Perubahan dan bug yang ditemukan dicatat di [CATATAN-PERBAIKAN.md](CATATAN-PERBAIKAN.md).
