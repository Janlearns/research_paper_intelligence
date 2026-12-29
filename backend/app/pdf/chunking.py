# FILE INI: memotong teks menjadi chunk (potongan).
# KENAPA DIPOTONG: LLM tidak perlu membaca seluruh paper, dan model embedding hanya
# sanggup membaca 256 token sekali jalan.
# ISTILAH: token = potongan kata, kira-kira 3/4 kata bahasa Inggris.
# PARENT = potongan besar yang dibaca LLM. CHILD = potongan kecil untuk pencarian.

# Callable = tipe untuk fungsi.
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

# langchain-text-splitters: pemotong teks. Versi "Recursive" mencoba memotong di
# paragraf dulu, lalu kalimat, lalu kata, supaya tidak terpotong di tengah kata.
from langchain_text_splitters import RecursiveCharacterTextSplitter

# transformers: library Hugging Face.
# AutoTokenizer = pemecah teks menjadi token, persis dengan cara model embedding
# melakukannya.
from transformers import AutoTokenizer

from app.core.config import get_settings
from app.pdf.sections import REFERENCES, Segment

# 500 token kira-kira 2 sampai 3 paragraf: cukup konteks, tapi tidak boros kuota LLM.
PARENT_TOKENS = 500
# Overlap = bagian yang diulang di potongan berikutnya, supaya kalimat di perbatasan
# tidak kehilangan konteks.
PARENT_OVERLAP = 50
# Harus di bawah 256, batas baca model all-MiniLM-L6-v2.
CHILD_TOKENS = 200
CHILD_OVERLAP = 30
MIN_TOKENS = 15  # di bawah ini biasanya cuma nomor halaman atau sisa tabel

# Nama untuk tipe "fungsi yang menerima teks lalu mengembalikan angka".
CountTokens = Callable[[str], int]


# Satu potongan besar, lengkap dengan halaman dan section asalnya.
@dataclass(frozen=True)
class ParentChunk:
    page: int
    section: str
    text: str
    token_count: int


# Memuat tokenizer butuh waktu, jadi cukup sekali.
@lru_cache
def get_token_counter() -> CountTokens:
    """Hitung token dengan tokenizer milik model embedding, bukan karakter."""
    # from_pretrained = ambil dari Hugging Face (diunduh saat pertama kali saja).
    tokenizer = AutoTokenizer.from_pretrained(get_settings().embedding_model)
    # Yang dikembalikan adalah fungsi. Penggunaannya: hitung = get_token_counter();
    # hitung("halo").
    return lambda text: len(
        # add_special_tokens=False = jangan hitung token pembuka dan penutup milik
        # model.
        tokenizer.encode(text, add_special_tokens=False, verbose=False)
    )


# Parent dan child memakai pemotong yang sama, hanya ukurannya yang beda.
def make_splitter(
    size: int, overlap: int, count_tokens: CountTokens
) -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        # Bawaannya menghitung huruf. Kita ganti supaya menghitung token.
        length_function=count_tokens,
        # Dicoba berurutan: paragraf, akhir kalimat, ganti baris, spasi, terakhir per
        # huruf.
        separators=["\n\n", ". ", "\n", " ", ""],
        # Titiknya tetap menempel di akhir kalimat, tidak pindah ke potongan berikutnya.
        keep_separator="end",
    )


# Dipanggil oleh ingest.py.
def make_parents(
    segments: list[Segment], count_tokens: CountTokens
) -> list[ParentChunk]:
    """Potong per halaman dan section, jadi citation satu chunk selalu pasti."""
    splitter = make_splitter(PARENT_TOKENS, PARENT_OVERLAP, count_tokens)
    parents = []
    for segment in segments:
        if segment.section == REFERENCES:
            continue  # daftar pustaka hanya mengotori hasil pencarian
        # Satu segment bisa menghasilkan satu atau beberapa potongan.
        for text in splitter.split_text(segment.text):
            tokens = count_tokens(text)
            if tokens >= MIN_TOKENS:
                parents.append(ParentChunk(segment.page, segment.section, text, tokens))
    return parents


# Dipanggil oleh retrieval/index.py saat membuat vektor.
def make_children(text: str, count_tokens: CountTokens) -> list[str]:
    """Potongan kecil untuk pencarian, supaya muat di batas 256 token model."""
    return make_splitter(CHILD_TOKENS, CHILD_OVERLAP, count_tokens).split_text(text)
