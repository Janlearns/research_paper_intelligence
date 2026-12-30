# FILE INI: pintu masuk aplikasi. Semua bagian dirakit di sini.
# CARA JALAN: "uvicorn app.main:app" artinya buka app/main.py lalu jalankan variabel
# app.
# ATURAN: jangan menulis logika di sini, cukup memasang bagian-bagiannya.

# logging: bawaan Python untuk mencatat kejadian ke terminal.
import logging

# AsyncIterator = tipe untuk fungsi async yang memakai yield. Hanya untuk keterangan
# tipe.
from collections.abc import AsyncIterator

# contextlib: bawaan Python. asynccontextmanager mengubah fungsi yang punya yield
# menjadi pasangan "sebelum" dan "sesudah".
from contextlib import asynccontextmanager

# FastAPI = class aplikasi utamanya.
from fastapi import FastAPI

# CORSMiddleware = penjaga yang menentukan website mana yang boleh memanggil API ini.
from fastapi.middleware.cors import CORSMiddleware

# OperationalError = error saat database tidak bisa dihubungi.
from sqlalchemy.exc import OperationalError

# Tiap nama di sini adalah satu file di folder app/api, isinya kumpulan endpoint.
from app.api import ask, chat, health, llm, papers, search, summaries

# Mengubah error internal menjadi pesan HTTP yang rapi.
from app.api.errors import register_error_handlers
from app.core.config import get_settings
from app.core.logging import setup_logging

# Membuat tabel yang belum ada.
from app.db.session import init_db

# Menyiapkan ChromaDB dan model embedding.
from app.retrieval.index import get_index

# Baris-baris ini jalan satu kali, saat file ini pertama kali dibuka oleh uvicorn.
settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


# lifespan = "umur hidup" server. Kode sebelum yield jalan saat server nyala, kode
# setelah yield jalan saat server dimatikan.
# async def = fungsi yang bisa menunggu tanpa membuat server macet. FastAPI mewajibkan
# lifespan berbentuk async.
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        # Buat tabel di MySQL kalau belum ada.
        init_db()
    # Paling sering terjadi karena Laragon belum dinyalakan, jadi beri petunjuk yang
    # jelas.
    except OperationalError:
        logger.error("MySQL tidak bisa dihubungi. Laragon sudah Start All?")
        # raise tanpa apa-apa = lempar lagi error yang sama, supaya server tetap gagal
        # nyala.
        raise
    # Hasilnya tidak disimpan di sini, karena get_index sudah memakai lru_cache.
    get_index()  # muat model embedding sekarang, bukan saat request pertama
    logger.info("Aplikasi nyala (environment=%s)", settings.environment)
    # Di titik ini server berjalan dan melayani request, sampai kamu menekan Ctrl+C.
    yield
    logger.info("Aplikasi mati")


# title dan version muncul di halaman /docs.
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)
# Middleware = kode yang dilewati setiap request, sebelum sampai ke endpoint.
# Browser melarang website memanggil alamat lain kecuali diizinkan. Izin itu disebut
# CORS.
app.add_middleware(
    CORSMiddleware,
    # Hanya frontend kita. Jangan diisi "*", karena artinya semua website boleh.
    allow_origins=[settings.frontend_origin],
    # "*" di sini artinya semua jenis request boleh: GET, POST, DELETE.
    allow_methods=["*"],
    # Izinkan browser mengirim cookie pengunjung (app/api/guest.py).
    allow_credentials=True,
    allow_headers=["*"],
)
# Pasang penanganan error dari app/api/errors.py.
register_error_handlers(app)
# include_router = tempelkan kumpulan endpoint dari file lain ke aplikasi ini.
app.include_router(health.router)
app.include_router(llm.router)
app.include_router(papers.router)
app.include_router(search.router)
app.include_router(ask.router)
app.include_router(chat.router)
app.include_router(summaries.router)
