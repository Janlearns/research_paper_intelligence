# FILE INI: test untuk membaca PDF, menebak section, memotong, dan endpoint upload.
# PDF untuk test dibuat langsung di sini, jadi tidak perlu menyimpan file contoh.

# pymupdf bukan cuma bisa membaca, tapi juga membuat PDF.
import pymupdf

# pytest: alat untuk menjalankan test.
import pytest

from app.pdf.chunking import make_children, make_parents
from app.pdf.extract import PageText, PdfError, clean_text, extract_pdf
from app.pdf.sections import Segment, split_sections
from tests.conftest import hitung_kata


# *halaman = boleh diisi berapa pun teks, semuanya terkumpul di satu tuple.
def buat_pdf(*halaman: str) -> bytes:
    doc = pymupdf.open()
    for teks in halaman:
        # (50, 50, 550, 800) = posisi kotak teks: kiri, atas, kanan, bawah.
        doc.new_page().insert_textbox((50, 50, 550, 800), teks, fontsize=10)
    return doc.tobytes()


# Teks * 8 = diulang 8 kali, supaya jumlah hurufnya melewati batas minimal.
ISI = "This sentence talks about the experiment in some detail. " * 8
# Dua halaman, meniru susunan paper asli.
PAPER = (
    f"A Study of Small Models\nAbstract\n{ISI}\n1\nIntroduction\n{ISI}",
    f"2 Methods\n{ISI}\nReferences\n[1] Someone. A paper title. 2020. {ISI}",
)


# Fungsi bantu: langsung dari teks tanpa membuat PDF, supaya test pendek.
def section_dari(*teks_halaman: str) -> list[tuple[int, str]]:
    pages = [PageText(i, t) for i, t in enumerate(teks_halaman, 1)]
    return [(s.page, s.section) for s in split_sections(pages)]


def test_kata_terpotong_disambung():
    assert clean_text("metho-\ndology") == "methodology"


def test_bukan_pdf_ditolak():
    # match = pesan errornya juga harus mengandung teks ini.
    with pytest.raises(PdfError, match="bukan PDF"):
        extract_pdf(b"halo")


# Halaman kosong dipakai sebagai pengganti PDF hasil scan.
def test_pdf_scan_ditolak():
    with pytest.raises(PdfError, match="scan"):
        extract_pdf(buat_pdf("", ""))


def test_section_dan_halaman():
    pages = extract_pdf(buat_pdf(*PAPER)).pages
    assert [(s.page, s.section) for s in split_sections(pages)] == [
        (1, "Unknown"),
        (1, "Abstract"),
        (1, "Introduction"),
        (2, "Methodology"),
        (2, "References"),
    ]


# Section tidak boleh hilang hanya karena pindah halaman.
def test_section_lanjut_ke_halaman_berikutnya():
    assert section_dari("1 Introduction\nisi", "masih isi") == [
        (1, "Introduction"),
        (2, "Introduction"),
    ]


def test_judul_tidak_baku_dipakai_apa_adanya():
    hasil = section_dari("1 Introduction\nisi\n2 Model Architecture\nisi")
    assert hasil[-1] == (1, "Model Architecture")


# Nomor 7 setelah nomor 1 tidak berurutan, jadi harus dianggap isi tabel.
def test_angka_di_tabel_bukan_judul():
    hasil = section_dari("1 Introduction\nisi\n7 Layers Of Encoder\nMethod\nisi")
    assert hasil == [(1, "Introduction")]


# all(...) = benar kalau semua isinya memenuhi syarat.
def test_chunk_tidak_melewati_batas_dan_references_dibuang():
    segments = [
        Segment(1, "Results", "kata " * 1200),
        Segment(2, "References", "kata " * 100),
    ]
    parents = make_parents(segments, hitung_kata)
    assert len(parents) >= 3
    assert all(p.token_count <= 500 for p in parents)
    assert {p.section for p in parents} == {"Results"}
    children = make_children(parents[0].text, hitung_kata)
    assert all(hitung_kata(c) <= 200 for c in children)


# files= mengirim file seperti form upload di browser: (nama, isi, jenis file).
def upload(client, data: bytes):
    return client.post("/papers", files={"file": ("a.pdf", data, "application/pdf")})


def test_upload_sampai_hapus(client, tmp_path):
    response = upload(client, buat_pdf(*PAPER))
    assert response.status_code == 201
    paper = response.json()
    assert paper["page_count"] == 2

    chunks = client.get(f"/papers/{paper['id']}/chunks").json()
    assert {c["section"] for c in chunks} >= {"Abstract", "Methodology"}
    assert len(list(tmp_path.rglob("*.pdf"))) == 1
    assert client.get(f"/papers/{paper['id']}/file").content.startswith(b"%PDF-")

    assert client.delete(f"/papers/{paper['id']}").status_code == 204
    assert client.get("/papers").json() == []
    assert list(tmp_path.rglob("*.pdf")) == []


def test_upload_dua_kali_ditolak(client):
    data = buat_pdf(*PAPER)
    upload(client, data)
    assert upload(client, data).status_code == 409


def test_upload_bukan_pdf(client):
    response = upload(client, b"halo")
    assert response.status_code == 422
    assert response.json()["detail"] == "File ini bukan PDF."
