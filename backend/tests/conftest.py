# FILE INI: perlengkapan yang dipakai bersama oleh semua test.
# Nama conftest.py khusus: pytest membacanya otomatis, tidak perlu di-import.
# ISTILAH: fixture = bahan yang disiapkan sebelum test. Test memintanya dengan menulis
# nama fixture sebagai parameter, contoh: def test_sesuatu(db).

# os: bawaan Python. os.environ = daftar environment variable.
import os

# Harus diisi sebelum modul app di-import, supaya test tidak menyentuh MySQL-mu
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

# re: bawaan Python untuk mencari pola di teks (regular expression).
import re

# zlib: bawaan Python. Di sini dipakai untuk mengubah kata menjadi angka yang tetap.
import zlib

# chromadb: database vektor.
import chromadb
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# StaticPool = selalu memakai satu koneksi yang sama. Wajib untuk SQLite di memori,
# karena koneksi baru berarti database baru yang kosong.
from sqlalchemy.pool import StaticPool

from app.api import limits
from app.api.guest import get_guest_id
from app.core.config import get_settings
from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.pdf.chunking import get_token_counter
from app.retrieval.index import SearchIndex, get_index


# split() memecah teks di setiap spasi. len() menghitung jumlahnya.
def hitung_kata(text: str) -> int:
    """Pengganti tokenizer asli, supaya test tidak perlu mengunduh model."""
    return len(text.split())


# Teks yang memakai kata-kata sama akan menghasilkan vektor yang mirip.
def embed_palsu(texts: list[str]) -> list[list[float]]:
    """Vektor dari kata yang muncul. Cukup untuk menguji alur, bukan kualitas."""
    vectors = []
    for text in texts:
        # Buat list berisi 256 angka 0.01. Tidak boleh nol semua, karena kemiripannya
        # jadi tidak bisa dihitung.
        vector = [0.01] * 256
        # [a-z]+ = satu atau lebih huruf kecil berurutan, alias satu kata.
        for word in re.findall(r"[a-z]+", text.lower()):
            # crc32 mengubah kata jadi angka. % 256 = sisa bagi, jadi hasilnya selalu 0
            # sampai 255.
            vector[zlib.crc32(word.encode()) % 256] += 1
        vectors.append(vector)
    return vectors


# @pytest.fixture menandai fungsi di bawahnya sebagai penyedia bahan untuk test.
# tmp_path = fixture bawaan pytest, berupa folder sementara yang berbeda tiap test.
@pytest.fixture
def index(tmp_path):
    client = chromadb.PersistentClient(
        path=str(tmp_path / "chroma"),
        settings=chromadb.Settings(anonymized_telemetry=False),
    )
    return SearchIndex(client, embed_palsu, hitung_kata)


# Database kosong yang baru untuk setiap test, jadi antar test tidak saling mengganggu.
@pytest.fixture
def db():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        # SQLite biasanya hanya boleh dipakai satu thread. FastAPI memakai beberapa
        # thread.
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    # Tanda () di ujung langsung memanggil pabriknya, jadi hasilnya satu session.
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        # Test berjalan di titik ini. Setelah test selesai, baris di bawahnya
        # membereskan.
        yield session
    engine.dispose()


# Parameter di sini juga fixture. pytest menyiapkannya dulu secara berurutan.
@pytest.fixture
def client(db: Session, index: SearchIndex, tmp_path, monkeypatch):
    # monkeypatch = mengganti nilai sementara, lalu mengembalikannya sendiri setelah
    # test.
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    # Hitungan pemakaian mulai dari nol di setiap test.
    limits.usage.clear()
    # Endpoint yang meminta get_db akan mendapat database test ini, bukan MySQL.
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_token_counter] = lambda: hitung_kata
    app.dependency_overrides[get_index] = lambda: index
    # Data buatan simpan() tidak punya pemilik, jadi client test memakai pemilik kosong.
    app.dependency_overrides[get_guest_id] = lambda: ""
    # Serahkan "browser palsu" ke test.
    yield TestClient(app)
    app.dependency_overrides.clear()
