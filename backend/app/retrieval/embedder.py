# FILE INI: mengubah teks menjadi embedding.
# ISTILAH: embedding = daftar angka (di sini 384 angka) yang mewakili arti teks.
# Dua teks yang artinya mirip akan punya angka yang mirip juga.

# Callable = tipe untuk fungsi.
from collections.abc import Callable
from functools import lru_cache

# sentence-transformers: library untuk menjalankan model embedding di komputer sendiri.
# Dipilih karena gratis, tanpa API key, dan isi paper tidak dikirim ke luar.
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings

# Tipe fungsi: menerima list teks, mengembalikan list vektor.
Embed = Callable[[list[str]], list[list[float]]]


@lru_cache
def get_embedder() -> Embed:
    """Muat model sekali saja, karena memuatnya makan beberapa detik."""
    # Pertama kali dijalankan akan mengunduh model, sekitar 90 MB. Setelah itu
    # tersimpan.
    model = SentenceTransformer(get_settings().embedding_model)

    # Fungsi di dalam fungsi. embed tetap bisa memakai variabel "model" di atasnya
    # walaupun get_embedder sudah selesai. Ini disebut closure.
    def embed(texts: list[str]) -> list[list[float]]:
        # normalize_embeddings=True menyamakan panjang semua vektor, supaya yang
        # dibandingkan hanya arahnya (artinya). tolist() = ubah dari array numpy menjadi
        # list Python biasa.
        return model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()

    # Tanpa kurung: yang dikembalikan fungsinya, bukan hasilnya.
    return embed
