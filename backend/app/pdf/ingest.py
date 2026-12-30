# FILE INI: mengatur seluruh proses dari upload sampai paper siap ditanya.
# ALUR: cek duplikat -> baca PDF -> potong -> simpan file -> simpan ke MySQL -> buat
# vektor.

# hashlib: bawaan Python untuk membuat hash, yaitu sidik jari dari isi file.
import hashlib

# logging: bawaan Python untuk mencatat kejadian ke terminal.
import logging

# pathlib: bawaan Python untuk mengurus alamat file.
from pathlib import Path

# select = membuat query SELECT tanpa menulis SQL.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Chunk, Paper
from app.pdf.chunking import CountTokens, make_parents
from app.pdf.extract import ExtractedPdf, PdfError, extract_pdf
from app.pdf.sections import split_sections
from app.retrieval.index import SearchIndex

logger = logging.getLogger(__name__)


# Membawa data paper lamanya, supaya pesannya bisa menyebut judulnya.
class DuplicatePaper(Exception):
    def __init__(self, paper: Paper) -> None:
        # super() = panggil __init__ milik class induk (Exception), untuk mengisi pesan
        # error.
        super().__init__(f"Paper ini sudah ada: {paper.title}")
        self.paper = paper


# Satu tempat untuk menentukan lokasi file. Memakai ID, bukan nama asli dari pengguna,
# karena nama asli bisa berisi karakter berbahaya seperti "../".
def pdf_path(paper_id: str) -> Path:
    return get_settings().data_dir / "uploads" / f"{paper_id}.pdf"


# Mengubah hasil potongan menjadi objek Chunk yang siap disimpan.
def build_chunks(
    paper_id: str, extracted: ExtractedPdf, count_tokens: CountTokens
) -> list[Chunk]:
    parents = make_parents(split_sections(extracted.pages), count_tokens)
    if not parents:
        raise PdfError("Tidak ada teks yang bisa dipakai dari PDF ini.")
    return [
        Chunk(
            id=f"{paper_id}-{position}",
            paper_id=paper_id,
            position=position,
            page=parent.page,
            section=parent.section[:100],
            text=parent.text,
            token_count=parent.token_count,
        )
        # enumerate memberi nomor urut mulai dari 0.
        for position, parent in enumerate(parents)
    ]


# Dipakai untuk upload baru dan juga proses ulang.
def index_paper(
    db: Session, index: SearchIndex, paper: Paper, chunks: list[Chunk]
) -> None:
    """Ganti chunk lama dengan yang baru, di MySQL dan di ChromaDB."""
    # Status disimpan dulu, supaya ketahuan kalau prosesnya terhenti di tengah.
    paper.status, paper.error = "processing", None
    # Mengosongkan list ini otomatis menghapus chunk lama, berkat cascade di models.py.
    paper.chunks = []
    paper.summary = None  # ringkasan lama merujuk ke chunk lama
    db.commit()
    try:
        paper.chunks = chunks
        # flush = kirim ke database tapi belum permanen. commit = jadikan permanen.
        db.flush()
        # Hapus vektor lama dulu, supaya tidak ada yang dobel.
        index.delete_paper(paper.id)
        index.add(chunks, paper.filename)
        paper.status = "ready"
        db.commit()
    # Exception = error apa pun. Kita catat statusnya, lalu dilempar lagi di bawah.
    except Exception as exc:
        # rollback = batalkan semua perubahan yang belum di-commit.
        db.rollback()
        paper.status, paper.error = "failed", str(exc)[:1000]
        db.commit()
        # Sama seperti logger.error, tapi menyertakan lokasi error lengkap.
        logger.exception("Paper %s gagal diindeks", paper.id)
        raise
    logger.info("Paper %s siap: %d chunk", paper.id, len(chunks))


# Fungsi utama. Dipanggil oleh endpoint POST /papers.
def ingest_pdf(
    db: Session,
    index: SearchIndex,
    data: bytes,
    filename: str,
    count_tokens: CountTokens,
    owner_id: str,
) -> Paper:
    # Isi file yang sama selalu menghasilkan teks yang sama, walaupun nama filenya beda.
    sha256 = hashlib.sha256(data).hexdigest()
    # scalar = ambil satu hasil saja, atau None kalau tidak ada.
    existing = db.scalar(
        select(Paper).where(Paper.owner_id == owner_id, Paper.sha256 == sha256)
    )
    if existing:
        raise DuplicatePaper(existing)

    extracted = extract_pdf(data)  # PdfError dilempar sebelum ada yang disimpan
    # Status belum diisi, jadi memakai nilai bawaan dari models.py.
    paper = Paper(
        title=extracted.title,
        filename=filename[:255],
        owner_id=owner_id,
        sha256=sha256,
        page_count=len(extracted.pages),
    )
    db.add(paper)
    db.flush()  # supaya paper.id terisi
    try:
        chunks = build_chunks(paper.id, extracted, count_tokens)
    # Batalkan paper yang tadi baru di-flush, supaya tidak ada data setengah jadi.
    except PdfError:
        db.rollback()
        raise

    path = pdf_path(paper.id)
    # Buat foldernya. parents=True = sekalian folder di atasnya. exist_ok=True = tidak
    # error kalau sudah ada.
    path.parent.mkdir(parents=True, exist_ok=True)
    # Simpan PDF asli, untuk ditampilkan lagi dan untuk proses ulang.
    path.write_bytes(data)
    index_paper(db, index, paper, chunks)
    return paper


def reindex_paper(
    db: Session, index: SearchIndex, paper: Paper, count_tokens: CountTokens
) -> None:
    """Proses ulang dari PDF yang tersimpan, misalnya setelah aturan berubah."""
    extracted = extract_pdf(pdf_path(paper.id).read_bytes())
    index_paper(db, index, paper, build_chunks(paper.id, extracted, count_tokens))


# Menghapus di tiga tempat: ChromaDB, MySQL, dan folder uploads.
def delete_paper(db: Session, index: SearchIndex, paper: Paper) -> None:
    # Vektor dulu. Kalau langkah berikutnya gagal, papernya masih bisa dihapus ulang
    index.delete_paper(paper.id)
    db.delete(paper)
    db.commit()
    # unlink = hapus file. missing_ok=True = tidak error kalau filenya memang sudah
    # tidak ada.
    pdf_path(paper.id).unlink(missing_ok=True)
