# FILE INI: menyimpan vektor dan mencarinya, memakai ChromaDB.
# ALUR SIMPAN: chunk besar -> dipotong kecil -> jadi vektor -> masuk ChromaDB.
# ALUR CARI: pertanyaan -> jadi vektor -> cari yang paling dekat -> kembalikan chunk
# besarnya.

from dataclasses import dataclass
from functools import lru_cache

# chromadb: database khusus vektor. Dipilih karena gratis dan jalan di dalam aplikasi
# kita, tanpa perlu menyalakan server terpisah.
import chromadb

# ClientAPI = tipe untuk penghubung ke ChromaDB. Hanya untuk keterangan tipe.
from chromadb.api import ClientAPI

from app.core.config import get_settings
from app.db.models import Chunk
from app.pdf.chunking import CountTokens, get_token_counter, make_children
from app.retrieval.embedder import Embed, get_embedder


# Satu hasil pencarian: chunk mana dan seberapa mirip.
@dataclass(frozen=True)
class Hit:
    chunk_id: str
    score: float  # cosine similarity: makin mendekati 1 makin mirip


class SearchIndex:
    """Satu-satunya bagian aplikasi yang tahu soal ChromaDB."""

    # Semua yang dibutuhkan dikirim dari luar, jadi test bisa memakai versi palsu.
    def __init__(
        self, client: ClientAPI, embed: Embed, count_tokens: CountTokens
    ) -> None:
        self._embed = embed
        self._count_tokens = count_tokens
        # collection = semacam tabel di ChromaDB. get_or_create = pakai yang ada, atau
        # buat baru.
        self._collection = client.get_or_create_collection(
            "paper_chunks",
            # cosine = mengukur kemiripan dari arah vektor. hnsw = cara mencari cepat
            # tanpa harus membandingkan dengan semua vektor satu per satu.
            configuration={"hnsw": {"space": "cosine"}},
            embedding_function=None,  # embedding kita hitung sendiri
        )

    # Memasukkan semua chunk dari satu paper.
    def add(self, chunks: list[Chunk], source_document: str) -> None:
        # Tiga list sejajar: isi urutan ke-0 di ketiganya milik potongan yang sama.
        ids, texts, metadatas = [], [], []
        for chunk in chunks:
            # Satu chunk besar menghasilkan beberapa potongan kecil bernomor i.
            for i, child in enumerate(make_children(chunk.text, self._count_tokens)):
                ids.append(f"{chunk.id}-{i}")
                texts.append(child)
                # metadata = keterangan yang ikut disimpan, dipakai untuk menyaring dan
                # melacak asalnya.
                metadatas.append(
                    {
                        "paper_id": chunk.paper_id,
                        "chunk_id": chunk.id,
                        "page_number": chunk.page,
                        "section": chunk.section,
                        "source_document": source_document,
                    }
                )
        self._collection.add(
            ids=ids,
            embeddings=self._embed(texts),
            documents=texts,
            metadatas=metadatas,
        )

    # Mengembalikan paling banyak top_k hasil, dari yang paling mirip.
    def search(self, query: str, paper_ids: list[str], top_k: int) -> list[Hit]:
        """Cari potongan kecil, lalu kembalikan chunk induknya tanpa duplikat."""
        if not paper_ids:
            return []
        # query menerima banyak pertanyaan sekaligus. Kita hanya kirim satu, jadi
        # dibungkus [ ].
        result = self._collection.query(
            query_embeddings=self._embed([query]),
            n_results=top_k * 4,  # satu induk bisa muncul lewat beberapa anak
            # $in = salah satu dari daftar ini. Ini yang mencegah paper lain ikut
            # terbaca.
            where={"paper_id": {"$in": paper_ids}},
            include=["metadatas", "distances"],
        )
        # Dict tidak bisa punya kunci kembar, jadi cocok untuk membuang duplikat.
        best: dict[str, Hit] = {}
        # zip = jalan di dua list bersamaan. strict=True = error kalau panjangnya beda.
        # [0] = hasil untuk pertanyaan pertama.
        for metadata, distance in zip(
            result["metadatas"][0], result["distances"][0], strict=True
        ):
            chunk_id = metadata["chunk_id"]
            # Hasil sudah terurut, jadi yang pertama muncul pasti skor terbaik
            # setdefault = isi hanya kalau kuncinya belum ada. 1 - distance mengubah
            # jarak jadi kemiripan.
            best.setdefault(chunk_id, Hit(chunk_id, 1 - distance))
        # Ambil isinya saja, lalu potong sebanyak top_k.
        return list(best.values())[:top_k]

    def delete_paper(self, paper_id: str) -> None:
        self._collection.delete(where={"paper_id": paper_id})


# Satu index untuk seluruh aplikasi.
@lru_cache
def get_index() -> SearchIndex:
    path = get_settings().data_dir / "chroma"
    # Persistent = disimpan ke disk. anonymized_telemetry=False = jangan kirim data
    # pemakaian ke pembuat ChromaDB.
    client = chromadb.PersistentClient(
        path=str(path), settings=chromadb.Settings(anonymized_telemetry=False)
    )
    return SearchIndex(client, get_embedder(), get_token_counter())
