# FILE INI: mengurus koneksi ke MySQL.
# ALUR: engine (kumpulan koneksi) -> SessionLocal (pabrik session) -> get_db (satu per
# request).

# Iterator = tipe untuk fungsi yang memakai yield.
from collections.abc import Iterator

# create_engine = membuat kumpulan koneksi dari DATABASE_URL.
from sqlalchemy import create_engine

# Session = sesi kerja.
# sessionmaker = pabrik yang membuat Session dengan pengaturan sama.
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Base

# Engine = kumpulan koneksi ke MySQL, cukup satu untuk seluruh aplikasi.
# pool_pre_ping mengecek koneksi dulu, jadi aman kalau Laragon habis direstart.
engine = create_engine(get_settings().database_url, pool_pre_ping=True)
# bind=engine = pakai koneksi di atas. expire_on_commit=False = setelah disimpan,
# objeknya tetap bisa dibaca tanpa bertanya lagi ke database.
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    """Buat tabel yang belum ada. Tabel yang sudah ada tidak diubah."""
    # metadata = catatan semua tabel yang mewarisi Base.
    Base.metadata.create_all(engine)


def get_db() -> Iterator[Session]:
    """Satu request dapat satu session, dan selalu ditutup di akhir."""
    # with = pakai lalu tutup otomatis, walaupun di tengahnya terjadi error.
    with SessionLocal() as db:
        # yield = "serahkan dulu nilainya, nanti lanjut lagi dari sini". FastAPI memakai
        # db untuk melayani request. Setelah selesai, baris berikutnya jalan dan session
        # ditutup.
        yield db
