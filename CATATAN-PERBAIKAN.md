# Catatan perbaikan

Catatan ini membahas kesalahan di kode yang kamu ketik sendiri, yaitu di folder
`research-paper-summarizer(backup)`. Folder itu tidak diubah. Versi yang benar ada di
folder ini, jadi kamu bisa membuka keduanya berdampingan.

## 1. Huruf besar di nama modul

File: `backend/app/llm/providers.py`, baris 1

```python
from dataClasses import dataclass   # salah
from dataclasses import dataclass   # benar
```

**Kenapa salah:** Python membedakan huruf besar dan kecil. Modul `dataClasses` tidak ada,
jadi muncul `ModuleNotFoundError`. File ini dipanggil `gateway.py`, lalu `llm.py`, lalu
`main.py`. Akibatnya satu huruf membuat seluruh backend dan semua test gagal jalan.

**Pelajaran:** baca error dari baris paling bawah. Di situ tertulis file dan penyebabnya.

## 2. Alamat provider kurang lengkap

File: `backend/app/llm/providers.py`, baris 8-13

| Provider | Yang kamu tulis | Yang benar |
|---|---|---|
| Groq | `https://api.groq.com` | `https://api.groq.com/openai/v1` |
| OpenRouter | `https://openrouter.ai/api` | `https://openrouter.ai/api/v1` |
| Gemini | `https://generativelanguage.googleapis.com` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Mistral | `https://api.mistral.ai` | `https://api.mistral.ai/v1` |

**Kenapa salah:** library menambahkan `/chat/completions` di belakang alamat ini. Kalau
bagian tengahnya hilang, yang dipanggil adalah halaman yang tidak ada.

## 3. Tanda `=` yang seharusnya `:`

File: `backend/app/llm/providers.py`, baris 49

```python
api_key = SecretStr = getattr(...)   # salah
api_key: SecretStr = getattr(...)    # benar
```

**Kenapa salah:** `nama: Tipe = nilai` berarti "variabel ini bertipe Tipe". Sedangkan
`a = b = nilai` mengisi dua variabel sekaligus, jadi nama `SecretStr` ikut tertimpa oleh
isi API key. Python tidak memunculkan error, makanya sulit terlihat.

## 4. Import dari tempat yang salah

File: `backend/app/agents/comparison.py`, baris 2

```python
from langchain_core import HumanMessage, SystemMessage            # salah
from langchain_core.messages import HumanMessage, SystemMessage   # benar
```

**Kenapa salah:** `langchain_core` adalah paket besarnya. Dua class itu disimpan di
bagian `messages`.

## 5. `return` terlalu menjorok

File: `backend/app/agents/comparison.py`, fungsi `collect_sources`

```python
for paper_id in ...:
    for query in queries:
        ...
    return list(found.values())   # salah: masih di dalam perulangan

for paper_id in ...:
    for query in queries:
        ...
return list(found.values())       # benar: setelah perulangan selesai
```

**Kenapa salah:** `return` langsung mengakhiri fungsi. Karena posisinya di dalam
perulangan, fungsi berhenti setelah paper pertama. Paper kedua tidak pernah dicari,
padahal tugasnya membandingkan.

## 6. Salah ketik nama kunci

File: `backend/app/agents/comparison.py`

```python
state.get("unsuported")    # salah
state.get("unsupported")   # benar
```

**Kenapa salah:** `.get()` mengembalikan `None` kalau kuncinya tidak ada, tanpa error.
Akibatnya daftar klaim yang ditolak selalu dianggap kosong, dan LLM bisa mengulang
kesalahan yang sama.

## 7. Nama folder dan file

- `backend/test/` seharusnya `backend/tests/`, karena `pyproject.toml` menunjuk ke `tests`.
- `DockerFile` seharusnya `Dockerfile`. Windows menganggap keduanya sama, tapi Linux
  tidak. Jadi bisa jalan di komputermu lalu gagal di GitHub Actions.

## Yang diubah dari kode acuan

**Port frontend.** `docker-compose.yml` sekarang membaca `FRONTEND_PORT` dari `.env`,
karena port 3000 di komputermu sedang dipakai Remotion Studio. Backend juga perlu tahu
alamat ini (`FRONTEND_ORIGIN`). Kalau tidak cocok, browser menolak jawabannya. Aturan
browser ini namanya CORS.

**Batas waktu panggilan LLM.** File: `backend/app/llm/gateway.py`. Saat diuji, satu
ringkasan tidak selesai dalam 280 detik, padahal batasnya tertulis 60 detik. Penyebabnya,
batas itu hanya menghitung jeda antar data yang masuk. OpenRouter mengirim spasi terus
selama antre, jadi hitungannya selalu mulai lagi dari nol. Sekarang total waktunya ikut
dibatasi, lalu gateway pindah ke model berikutnya. Test-nya bernama
`test_jawaban_menetes_dihentikan`.

**Guest session.** File: `backend/app/api/guest.py`. Tiap browser mendapat ID acak di
cookie, dan setiap paper serta percakapan ditandai pemiliknya. Data milik orang lain
dijawab seolah tidak ada. Alamat backend di frontend berubah dari `127.0.0.1` ke
`localhost`, karena browser menganggap keduanya website berbeda dan tidak mengirim
cookie-nya. Test-nya ada di `backend/tests/test_guest.py`.

**Batas pemakaian.** File: `backend/app/api/limits.py`. Tanpa ini, satu orang bisa
menghabiskan kuota API key-mu. Dihitung per alamat IP, karena cookie bisa dihapus untuk
mendapat jatah baru. Endpoint `/llm/test` juga ditutup di production. Test-nya ada di
`backend/tests/test_limits.py`.

## Salah ketik di `.env`

`DATABASE_URL` berisi `Ccharset`, seharusnya `charset`. Akibatnya backend berhenti saat
baru dinyalakan. API key juga sempat tertulis di `.env.example`. File itu ikut masuk Git,
jadi key hanya boleh ditulis di `.env`.
