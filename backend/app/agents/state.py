# FILE INI: data yang dioper antar agent.
# ISTILAH: agent = fungsi yang memakai LLM untuk satu tugas khusus.
# State = catatan bersama. Tiap agent membaca isinya, lalu menambahkan hasil kerjanya.

# dataclass = class penyimpan data yang ringkas.
from dataclasses import dataclass

# Literal = nilai dari daftar tertentu.
# TypedDict = dict biasa yang nama dan tipe isinya ditentukan. LangGraph memakai bentuk
# dict seperti ini.
from typing import Literal, TypedDict

from sqlalchemy.orm import Session

from app.llm.gateway import LLMGateway
from app.rag.schemas import Draft
from app.retrieval.index import SearchIndex
from app.retrieval.retriever import Source

# Nama agent yang boleh dipilih supervisor.
AgentName = Literal["research", "summary", "comparison"]


# Alat kerja, dipisah dari State karena isinya tidak berubah selama proses berjalan.
@dataclass(frozen=True)
class Tools:
    """Hal yang dipakai bersama oleh semua agent."""

    db: Session
    index: SearchIndex
    gateway: LLMGateway
    model: str | None = None  # model pilihan pengguna


# total=False = semua isinya boleh belum ada, karena diisi bertahap.
class TeamState(TypedDict, total=False):
    """Catatan bersama. Tiap agent membaca lalu mengisi bagiannya."""

    # Diisi di awal
    # Pesan asli dari pengguna.
    user_message: str
    history: str
    paper_ids: list[str]

    # Diisi supervisor
    # Siapa yang ditugaskan.
    agent: AgentName
    # Pertanyaan yang sudah dilengkapi dari riwayat.
    question: str
    search_query: str

    # Diisi agent spesialis
    sources: list[Source]
    draft: Draft
    model_used: str
    # Sudah berapa kali dicoba. Dipakai untuk mencegah pengulangan tanpa akhir.
    attempts: int

    # Diisi verifier
    # Klaim yang ditolak karena tidak didukung sumbernya.
    unsupported: list[str]
