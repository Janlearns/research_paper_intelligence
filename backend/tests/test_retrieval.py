# FILE INI: test untuk menyimpan dan mencari vektor, memakai embedding palsu.
# Embedding palsu cukup menghitung kata yang sama, jadi test cepat dan tidak mengunduh
# model.

# pytest: alat untuk menjalankan test.
import pytest

from app.db.models import Chunk, Paper
from app.pdf.ingest import index_paper
from app.retrieval.retriever import retrieve
from tests.test_pdf import PAPER, buat_pdf, upload


# Fungsi bantu: simpan satu paper dengan beberapa chunk, tanpa membuat PDF.
# *teks = boleh berapa pun teks, masing-masing menjadi satu chunk di halaman berbeda.
def simpan(db, index, nama: str, *teks: str) -> Paper:
    # ljust(64, "0") = tambahkan angka 0 di kanan sampai panjangnya 64.
    paper = Paper(title=nama, filename=f"{nama}.pdf", sha256=nama.ljust(64, "0"))
    db.add(paper)
    db.flush()
    chunks = [
        Chunk(
            id=f"{paper.id}-{i}",
            paper_id=paper.id,
            position=i,
            page=i + 1,
            section="Results",
            text=t,
            token_count=len(t.split()),
        )
        for i, t in enumerate(teks)
    ]
    index_paper(db, index, paper, chunks)
    return paper


# "which dataset" harus lebih dekat ke teks tentang dataset daripada ucapan terima
# kasih.
def test_yang_paling_mirip_di_urutan_pertama(db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet", "we thank our sponsors")
    hasil = retrieve(db, index, "which dataset", [paper.id])
    assert hasil[0].page == 1
    assert hasil[0].paper_title == "a"
    assert hasil[0].score > hasil[1].score


def test_paper_lain_tidak_ikut(db, index):
    a = simpan(db, index, "a", "the dataset is ImageNet")
    simpan(db, index, "b", "the dataset is COCO")
    hasil = retrieve(db, index, "dataset", [a.id])
    # {... for ...} = set comprehension: kumpulan nilai unik.
    assert {s.paper_id for s in hasil} == {a.id}


# Teksnya panjang, jadi punya banyak potongan kecil. Hasilnya tetap harus satu.
def test_satu_induk_muncul_sekali(db, index):
    paper = simpan(db, index, "a", "dataset " * 600)
    assert len(retrieve(db, index, "dataset", [paper.id])) == 1


def test_tanpa_paper_hasilnya_kosong(db, index):
    assert retrieve(db, index, "dataset", []) == []


# Proses ulang harus menghasilkan chunk yang sama persis, bukan dua kali lipat.
def test_reindex_tidak_menggandakan(client):
    paper_id = upload(client, buat_pdf(*PAPER)).json()["id"]
    sebelum = client.get(f"/papers/{paper_id}/chunks").json()
    assert client.post(f"/papers/{paper_id}/reindex").json()["status"] == "ready"
    assert client.get(f"/papers/{paper_id}/chunks").json() == sebelum


def test_hapus_paper_juga_menghapus_vektor(client, index):
    paper_id = upload(client, buat_pdf(*PAPER)).json()["id"]
    params = {"q": "experiment", "paper_id": paper_id}
    assert client.get("/search", params=params).json()
    client.delete(f"/papers/{paper_id}")
    assert index.search("experiment", [paper_id], 5) == []


# Kalau ChromaDB rusak, statusnya harus "failed", bukan menggantung di "processing".
def test_gagal_indeks_ditandai(db, index, monkeypatch):
    # Fungsi pengganti yang sengaja selalu gagal.
    def rusak(*args):
        raise RuntimeError("chroma mati")

    monkeypatch.setattr(index, "add", rusak)
    with pytest.raises(RuntimeError):
        simpan(db, index, "a", "teks")
    paper = db.query(Paper).one()
    assert paper.status == "failed"
    assert paper.chunks == []
