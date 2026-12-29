# FILE INI: menggabungkan hasil pencarian ChromaDB dengan data lengkap di MySQL.
# KENAPA DUA DATABASE: ChromaDB jago mencari yang mirip, MySQL jago menyimpan data rapi.

from dataclasses import dataclass

# select = query SELECT.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Paper
from app.retrieval.index import SearchIndex

# Jumlah chunk yang diberikan ke LLM. Terlalu sedikit bisa kurang info, terlalu banyak
# boros kuota dan bikin LLM bingung.
TOP_K = 5


# Semua yang dibutuhkan untuk menampilkan citation ada di sini.
@dataclass(frozen=True)
class Source:
    """Satu chunk yang ditemukan, lengkap dengan asalnya."""

    chunk_id: str
    paper_id: str
    paper_title: str
    page: int
    section: str
    text: str
    score: float


def retrieve(
    db: Session,
    index: SearchIndex,
    query: str,
    paper_ids: list[str],
    top_k: int = TOP_K,
) -> list[Source]:
    # Langkah 1: cari di ChromaDB. Yang didapat baru ID dan skornya.
    hits = index.search(query, paper_ids, top_k)
    # Langkah 2: ambil isi lengkapnya dari MySQL dalam satu query.
    # join = gabungkan dua tabel. in_ = salah satu dari daftar ID.
    rows = db.execute(
        select(Chunk, Paper.title)
        .join(Paper, Paper.id == Chunk.paper_id)
        .where(Chunk.id.in_([hit.chunk_id for hit in hits]))
    )
    # Dict supaya bisa mengambil chunk berdasarkan ID dengan cepat.
    found = {chunk.id: (chunk, title) for chunk, title in rows}
    sources = []
    # Urutannya mengikuti hits, karena MySQL tidak menjamin urutan hasil.
    for hit in hits:
        if hit.chunk_id not in found:
            continue  # vektornya masih ada tapi papernya sudah dihapus
        # Membongkar pasangan menjadi dua variabel.
        chunk, title = found[hit.chunk_id]
        sources.append(
            Source(
                chunk_id=chunk.id,
                paper_id=chunk.paper_id,
                paper_title=title,
                page=chunk.page,
                section=chunk.section,
                text=chunk.text,
                # Bulatkan jadi 4 angka di belakang koma.
                score=round(hit.score, 4),
            )
        )
    return sources
