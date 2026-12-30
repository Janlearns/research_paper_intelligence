# FILE INI: endpoint untuk upload, melihat, dan menghapus paper.
# ATURAN: endpoint hanya menerima data dan mengirim jawaban. Kerjanya ada di
# pdf/ingest.py.

# datetime = tipe data tanggal dan jam.
from datetime import datetime

# Annotated = tipe ditambah keterangan (misalnya Depends).
from typing import Annotated

# UploadFile = file yang di-upload. Butuh paket python-multipart supaya bisa jalan.
# HTTPException = kirim status error.
# Depends = minta FastAPI menyiapkan nilainya.
from fastapi import APIRouter, Depends, HTTPException, UploadFile

# FileResponse = mengirim file dari disk ke browser.
from fastapi.responses import FileResponse

# BaseModel = bentuk data.
# ConfigDict = pengaturan untuk bentuk itu.
from pydantic import BaseModel, ConfigDict

# select = query SELECT. Session (baris bawah) = sesi kerja database.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.guest import GuestDep
from app.api.limits import limit_uploads
from app.core.config import Settings, get_settings
from app.db.models import Chunk, Paper
from app.db.session import get_db
from app.pdf.chunking import CountTokens, get_token_counter
from app.pdf.extract import PdfError

# Kode kita sendiri yang mengerjakan prosesnya.
from app.pdf.ingest import (
    DuplicatePaper,
    delete_paper,
    ingest_pdf,
    pdf_path,
    reindex_paper,
)
from app.retrieval.index import SearchIndex, get_index

# Semua alamat di file ini diawali /papers.
router = APIRouter(prefix="/papers", tags=["papers"])

# Tiga baris ini memberi nama pendek untuk dependency yang dipakai berulang-ulang.
DbDep = Annotated[Session, Depends(get_db)]
IndexDep = Annotated[SearchIndex, Depends(get_index)]
CountTokensDep = Annotated[CountTokens, Depends(get_token_counter)]


# Data paper yang dikirim keluar. Kolom internal seperti sha256 sengaja tidak ikut.
class PaperOut(BaseModel):
    # from_attributes=True = boleh dibuat langsung dari objek database.
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    filename: str
    page_count: int
    status: str
    created_at: datetime


# Bentuk data satu chunk.
class ChunkOut(BaseModel):
    """source_document ada di paper: ambil lewat paper_id."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    paper_id: str
    page: int
    section: str
    token_count: int
    text: str


# paper_id diambil FastAPI dari alamat. Dipakai oleh semua endpoint yang butuh satu
# paper.
def find_paper(paper_id: str, db: DbDep, guest_id: GuestDep) -> Paper:
    # db.get = cari berdasarkan primary key.
    paper = db.get(Paper, paper_id)
    # Milik orang lain dijawab sama dengan tidak ada, supaya keberadaannya tidak bocor.
    if paper is None or paper.owner_id != guest_id:
        # 404 = tidak ditemukan.
        raise HTTPException(404, "Paper tidak ditemukan")
    return paper


# Endpoint cukup menulis "paper: PaperDep", dan pengecekan 404 sudah termasuk.
PaperDep = Annotated[Paper, Depends(find_paper)]


# Untuk endpoint yang menerima daftar ID di body atau query, bukan di alamat.
def own_papers(db: Session, guest_id: str, paper_ids: list[str]) -> list[str]:
    """Sisakan paper yang siap dan milik pengunjung ini. Duplikat dibuang."""
    query = select(Paper.id).where(
        Paper.id.in_(paper_ids), Paper.owner_id == guest_id, Paper.status == "ready"
    )
    milik = set(db.scalars(query))
    # dict.fromkeys = cara singkat membuang duplikat tanpa mengubah urutan.
    return [paper_id for paper_id in dict.fromkeys(paper_ids) if paper_id in milik]


# 201 = berhasil dibuat. response_model = saring jawabannya sesuai PaperOut.
# def biasa, bukan async def: prosesnya berat, jadi FastAPI menaruhnya di thread
# terpisah supaya server tetap bisa melayani request lain.
@router.post(
    "",
    status_code=201,
    response_model=PaperOut,
    dependencies=[Depends(limit_uploads)],
)
def upload_paper(
    file: UploadFile,
    db: DbDep,
    index: IndexDep,
    count_tokens: CountTokensDep,
    guest_id: GuestDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Paper:
    # Ubah megabyte menjadi byte.
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)  # tidak pernah membaca lebih dari batas
    if len(data) > limit:
        # 413 = file terlalu besar.
        raise HTTPException(413, f"Ukuran maksimal {settings.max_upload_mb} MB")
    try:
        return ingest_pdf(
            db, index, data, file.filename or "paper.pdf", count_tokens, guest_id
        )
    except PdfError as exc:
        # 422 = file diterima, tapi isinya tidak bisa diproses.
        raise HTTPException(422, str(exc)) from exc
    except DuplicatePaper as exc:
        # 409 = bentrok dengan data yang sudah ada.
        raise HTTPException(409, str(exc)) from exc


# GET /papers = daftar paper milik pengunjung ini, yang terbaru di atas (desc = menurun).
@router.get("", response_model=list[PaperOut])
def list_papers(db: DbDep, guest_id: GuestDep) -> list[Paper]:
    query = select(Paper).where(Paper.owner_id == guest_id)
    return list(db.scalars(query.order_by(Paper.created_at.desc())))


# {paper_id} = bagian alamat yang berubah-ubah, contoh: /papers/836dab...
@router.get("/{paper_id}", response_model=PaperOut)
def get_paper(paper: PaperDep) -> Paper:
    return paper


@router.get("/{paper_id}/file")
def get_file(paper: PaperDep) -> FileResponse:
    path = pdf_path(paper.id)
    if not path.exists():
        raise HTTPException(404, "File PDF-nya sudah tidak ada")
    # inline = dibuka di browser, jadi alamat #page=5 bisa langsung lompat halaman
    return FileResponse(
        path, media_type="application/pdf", content_disposition_type="inline"
    )


# Untuk memeriksa hasil potongan. Berguna saat mencari penyebab jawaban yang aneh.
@router.get("/{paper_id}/chunks", response_model=list[ChunkOut])
def list_chunks(paper: PaperDep, db: DbDep) -> list[Chunk]:
    query = select(Chunk).where(Chunk.paper_id == paper.id).order_by(Chunk.position)
    return list(db.scalars(query))


# Proses ulang tanpa upload lagi, misalnya setelah kamu mengubah ukuran chunk.
@router.post("/{paper_id}/reindex", response_model=PaperOut)
def reindex(
    paper: PaperDep, db: DbDep, index: IndexDep, count_tokens: CountTokensDep
) -> Paper:
    reindex_paper(db, index, paper, count_tokens)
    return paper


# 204 = berhasil, dan tidak ada isi yang dikirim balik.
@router.delete("/{paper_id}", status_code=204)
def remove_paper(paper: PaperDep, db: DbDep, index: IndexDep) -> None:
    delete_paper(db, index, paper)
