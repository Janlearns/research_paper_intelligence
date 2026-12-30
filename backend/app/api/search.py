# FILE INI: endpoint untuk mencoba pencarian tanpa LLM.
# KEGUNAAN: kalau jawaban AI aneh, cek di sini dulu apakah chunk yang ditemukan sudah
# benar.

# Annotated = tipe ditambah aturan.
from typing import Annotated

# Query = aturan untuk nilai setelah tanda tanya di alamat, contoh: /search?q=dataset.
from fastapi import APIRouter, Query

from app.api.guest import GuestDep
from app.api.papers import DbDep, IndexDep, own_papers
from app.retrieval.retriever import TOP_K, Source, retrieve

# Alamat di file ini diawali /search.
router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(
    # q wajib diisi, minimal 2 huruf dan maksimal 1000.
    q: Annotated[str, Query(min_length=2, max_length=1000)],
    # list = boleh diulang: ?paper_id=abc&paper_id=def.
    paper_id: Annotated[list[str], Query(min_length=1)],
    db: DbDep,
    index: IndexDep,
    guest_id: GuestDep,
    # ge = lebih besar atau sama dengan. le = lebih kecil atau sama dengan.
    top_k: Annotated[int, Query(ge=1, le=20)] = TOP_K,
) -> list[Source]:
    return retrieve(db, index, q, own_papers(db, guest_id, paper_id), top_k)
