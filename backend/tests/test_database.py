# FILE INI: test untuk koneksi dan tabel papers.

import pytest

# IntegrityError = error saat aturan tabel dilanggar, misalnya data kembar.
from sqlalchemy.exc import IntegrityError

from app.db.models import Paper


# Parameter "client" diisi otomatis dari fixture di conftest.py.
def test_health_db(client):
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json() == {"database": "ok"}


# Yang diuji: nilai default di model benar-benar terisi.
def test_paper_dapat_id_dan_status_otomatis(db):
    # "x" * 64 = huruf x diulang 64 kali, sebagai pengganti sha256 asli.
    paper = Paper(title="Judul", filename="a.pdf", sha256="x" * 64)
    # add = masukkan ke antrean. commit = benar-benar simpan ke database.
    db.add(paper)
    db.commit()

    assert len(paper.id) == 32
    assert paper.status == "processing"


# Yang diuji: aturan unique pada kolom sha256.
def test_file_yang_sama_ditolak(db):
    db.add(Paper(title="A", filename="a.pdf", sha256="x" * 64))
    db.commit()
    db.add(Paper(title="B", filename="b.pdf", sha256="x" * 64))
    # Test lulus kalau penyimpanan kedua ditolak.
    with pytest.raises(IntegrityError):
        db.commit()
