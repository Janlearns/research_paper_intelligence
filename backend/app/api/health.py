# FILE INI: endpoint untuk mengecek apakah server (dan database) hidup.
# ALUR: browser minta /health -> fungsi health_check jalan -> hasilnya dikirim sebagai
# JSON.

# logging: bawaan Python untuk mencatat kejadian ke terminal.
import logging

# Annotated = menempelkan keterangan tambahan pada sebuah tipe.
# Literal = nilainya hanya boleh dari daftar yang ditulis.
from typing import Annotated, Literal

# fastapi: library untuk membuat API.
# APIRouter = kumpulan endpoint yang nanti dipasang ke aplikasi utama di main.py.
# Depends = "tolong siapkan nilai ini dulu sebelum fungsiku dijalankan".
# HTTPException = cara mengirim status error (misalnya 503) ke pengguna.
from fastapi import APIRouter, Depends, HTTPException

# BaseModel = class induk untuk menentukan bentuk data yang masuk atau keluar.
from pydantic import BaseModel

# sqlalchemy: library untuk bicara dengan database.
# text = menandai teks sebagai SQL.
from sqlalchemy import text

# SQLAlchemyError = induk dari semua error database.
from sqlalchemy.exc import SQLAlchemyError

# Session = satu sesi kerja dengan database.
from sqlalchemy.orm import Session

# Ini kode kita sendiri: app/core/config.py.
from app.core.config import Settings, get_settings

# get_db menyediakan Session untuk satu request.
from app.db.session import get_db

# __name__ = nama file ini (app.api.health), supaya di log kelihatan asalnya.
logger = logging.getLogger(__name__)
# tags = nama kelompok yang muncul di halaman /docs.
router = APIRouter(tags=["health"])


# Bentuk jawaban /health. FastAPI mengecek jawaban kita terhadap bentuk ini, dan
# menampilkannya di /docs.
class HealthResponse(BaseModel):
    status: Literal["ok"]
    app_name: str
    version: str
    environment: str


# Decorator: kalau ada request GET ke /health, jalankan fungsi di bawahnya.
# GET dipakai untuk mengambil data, tanpa mengubah apa pun.
@router.get("/health")
def health_check(
    # Dibaca: "settings bertipe Settings, dan nilainya diambil dari get_settings".
    # Fungsi ini tidak mengambil settings sendiri. Karena itu, test bisa menggantinya.
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    # FastAPI otomatis mengubah objek ini menjadi JSON.
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


# Endpoint terpisah, supaya ketahuan yang mati itu server atau database-nya.
# dict[str, str] = kamus yang kunci dan isinya sama-sama teks.
@router.get("/health/db")
def database_check(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    # try/except: coba jalankan, dan kalau gagal tangani errornya, jangan biarkan server
    # crash.
    try:
        # SELECT 1 adalah query paling ringan. Tujuannya hanya mengetes koneksi.
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        # %s = tempat kosong untuk teks, diisi oleh exc (error yang tertangkap).
        logger.error("Database tidak bisa dihubungi: %s", exc)
        # raise = lemparkan error. 503 = layanan sedang tidak tersedia.
        # "from exc" menyimpan error aslinya, supaya gampang dilacak di log.
        raise HTTPException(503, "Database tidak bisa dihubungi") from exc
    return {"database": "ok"}
