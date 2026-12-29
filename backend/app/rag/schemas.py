# FILE INI: bentuk data untuk jawaban.
# ADA DUA KELOMPOK: Draft = yang ditulis LLM. Answer = yang sudah dicek dan dikirim ke
# pengguna.
# KENAPA DIPISAH: LLM bisa mengarang nomor halaman. Jadi LLM hanya boleh menyebut nomor
# sumber, lalu kode kita yang mengambil halamannya dari database.

# pydantic: mengecek data. Field(description=...) ikut dikirim ke LLM sebagai petunjuk,
# karena itu ditulis dalam bahasa Inggris.
from pydantic import BaseModel, Field


class DraftClaim(BaseModel):
    """Satu fakta dari LLM. Sumbernya cuma nomor, bukan halaman."""

    # Label pendek, dipakai di ringkasan dan perbandingan.
    heading: str = Field(default="", description="Short topic label, may be empty")
    text: str = Field(description="One factual statement from the sources")
    # Contoh: [1, 3] = didukung oleh sumber nomor 1 dan 3.
    sources: list[int] = Field(description="Numbers of the sources that support it")


class Draft(BaseModel):
    """Bentuk JSON yang harus dibalas LLM."""

    claims: list[DraftClaim] = Field(
        description="Facts found in the sources. Empty if the sources do not say"
    )
    interpretation: str = Field(
        default="", description="Your own reading of the facts, may be empty"
    )


# Asal-usul sebuah fakta. text = kutipan asli yang dibuka saat citation diklik.
class Citation(BaseModel):
    chunk_id: str
    paper_id: str
    paper_title: str
    page: int
    section: str
    text: str


# Satu fakta beserta semua sumbernya.
class Claim(BaseModel):
    heading: str
    text: str
    citations: list[Citation]


class Answer(BaseModel):
    """Jawaban yang dikirim ke pengguna."""

    # False = jawabannya memang tidak ada di paper.
    found: bool
    claims: list[Claim]
    # Pendapat AI. Dipisah dari claims supaya pembaca tidak mengiranya fakta dari paper.
    interpretation: str
    # Model mana yang menjawab, contoh: "groq:openai/gpt-oss-120b".
    model: str
