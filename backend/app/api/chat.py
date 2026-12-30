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

# select = membuat query SELECT.
from sqlalchemy import select

from app.agents.graph import run_team
from app.api.guest import GuestDep
from app.api.limits import limit_questions
from app.api.llm import GatewayDep
from app.api.papers import DbDep, IndexDep, own_papers
from app.db.models import ChatMessage, ChatSession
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
def find_session(session_id: str, db: DbDep, guest_id: GuestDep) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.owner_id != guest_id:
        raise HTTPException(404, "Percakapan tidak ditemukan")
    return session


SessionDep = Annotated[ChatSession, Depends(find_session)]


# Memastikan semua paper ada dan siap, sebelum percakapan dibuat.
@router.post("", status_code=201, response_model=SessionOut)
def create_session(body: SessionCreate, db: DbDep, guest_id: GuestDep) -> ChatSession:
    paper_ids = own_papers(db, guest_id, body.paper_ids)
    # Jumlahnya beda = ada yang tidak ditemukan atau belum siap.
    if len(paper_ids) != len(set(body.paper_ids)):
        raise HTTPException(404, "Ada paper yang tidak ditemukan atau belum siap")
    session = ChatSession(owner_id=guest_id, paper_ids=paper_ids)
    db.add(session)
    db.commit()
    return session


# Semua percakapan milik pengunjung ini, yang terbaru di atas.
@router.get("", response_model=list[SessionOut])
def list_sessions(db: DbDep, guest_id: GuestDep) -> list[ChatSession]:
    query = select(ChatSession).where(ChatSession.owner_id == guest_id)
    return list(db.scalars(query.order_by(ChatSession.created_at.desc())))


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
@router.post(
    "/{session_id}/messages",
    status_code=201,
    response_model=MessageOut,
    dependencies=[Depends(limit_questions)],
)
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
