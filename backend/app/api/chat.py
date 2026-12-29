# FILE INI: endpoint percakapan (session) dan pesannya.
# ALUR KIRIM PESAN: ambil riwayat -> susun jawaban -> simpan tanya jawab -> kirim ke
# pengguna.

# datetime = tipe tanggal dan jam.
from datetime import datetime

# Annotated = tipe ditambah keterangan.
from typing import Annotated

# HTTPException = kirim status error.
# Depends = minta FastAPI menyiapkan nilainya.
from fastapi import APIRouter, Depends, HTTPException

# BaseModel = bentuk data.
# ConfigDict = pengaturannya.
# Field = aturan panjang.
from pydantic import BaseModel, ConfigDict, Field

# func = fungsi bawaan SQL, misalnya func.count() untuk menghitung baris.
from sqlalchemy import func, select

from app.agents.graph import run_team
from app.api.llm import GatewayDep
from app.api.papers import DbDep, IndexDep
from app.db.models import ChatMessage, ChatSession, Paper
from app.memory.history import format_history, save_turn
from app.rag.schemas import Answer

# Alamat di file ini diawali /sessions.
router = APIRouter(prefix="/sessions", tags=["chat"])


# Data untuk membuat percakapan baru: paper mana yang mau dibahas.
class SessionCreate(BaseModel):
    paper_ids: list[str] = Field(min_length=1, max_length=10)


# Data untuk mengirim satu pertanyaan.
class MessageCreate(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    model: str | None = None


# Info singkat percakapan, untuk daftar di sidebar.
class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    paper_ids: list[str]
    created_at: datetime


# Satu pesan. answer kosong kalau pesannya dari pengguna.
class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    text: str
    answer: Answer | None


# Mewarisi semua isi SessionOut, lalu ditambah daftar pesannya.
class SessionDetail(SessionOut):
    messages: list[MessageOut]


# Dipakai semua endpoint yang butuh satu percakapan, lengkap dengan pengecekan 404.
def find_session(session_id: str, db: DbDep) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(404, "Percakapan tidak ditemukan")
    return session


SessionDep = Annotated[ChatSession, Depends(find_session)]


# Memastikan semua paper ada dan siap, sebelum percakapan dibuat.
@router.post("", status_code=201, response_model=SessionOut)
def create_session(body: SessionCreate, db: DbDep) -> ChatSession:
    # Cara singkat membuang duplikat tanpa mengubah urutan.
    paper_ids = list(dict.fromkeys(body.paper_ids))
    # Hitung berapa paper yang ID-nya cocok dan statusnya sudah ready.
    query = select(func.count()).where(Paper.id.in_(paper_ids), Paper.status == "ready")
    # Jumlahnya beda = ada yang tidak ditemukan atau belum siap.
    if db.scalar(query) != len(paper_ids):
        raise HTTPException(404, "Ada paper yang tidak ditemukan atau belum siap")
    session = ChatSession(paper_ids=paper_ids)
    db.add(session)
    db.commit()
    return session


# Semua percakapan, yang terbaru di atas.
@router.get("", response_model=list[SessionOut])
def list_sessions(db: DbDep) -> list[ChatSession]:
    query = select(ChatSession).order_by(ChatSession.created_at.desc())
    return list(db.scalars(query))


# Pesan-pesannya ikut terkirim karena SessionDetail punya kolom messages.
@router.get("/{session_id}", response_model=SessionDetail)
def get_session(session: SessionDep) -> ChatSession:
    return session


# Semua pesannya ikut terhapus berkat cascade di models.py.
@router.delete("/{session_id}", status_code=204)
def delete_session(session: SessionDep, db: DbDep) -> None:
    db.delete(session)
    db.commit()


# Endpoint utama aplikasi ini.
@router.post("/{session_id}/messages", status_code=201, response_model=MessageOut)
def send_message(
    body: MessageCreate,
    session: SessionDep,
    db: DbDep,
    index: IndexDep,
    gateway: GatewayDep,
) -> ChatMessage:
    # Serahkan ke tim agent. Riwayat dikirim supaya pertanyaan lanjutan bisa dipahami.
    answer = run_team(
        db,
        index,
        gateway,
        body.question,
        session.paper_ids,
        history=format_history(db, session),
        model=body.model,
    )
    # Kalau langkah sebelumnya gagal, baris ini tidak tercapai dan tidak ada yang
    # tersimpan.
    return save_turn(db, session, body.question, answer)
