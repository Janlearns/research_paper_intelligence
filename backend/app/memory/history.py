# FILE INI: memory percakapan, yaitu membaca riwayat dan menyimpan tanya jawab baru.
# KENAPA PERLU: LLM tidak mengingat apa pun. Setiap panggilan mulai dari nol, jadi
# riwayatnya harus kita kirim ulang setiap kali.

# select = query SELECT.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ChatMessage, ChatSession
from app.rag.schemas import Answer

# Dibatasi supaya prompt tidak terus membesar dan kuota tidak cepat habis.
HISTORY_MESSAGES = 6  # 3 tanya jawab terakhir
# Pesan yang sangat panjang dipotong.
MAX_CHARS_PER_MESSAGE = 800


# Versi teks biasa dari jawaban, untuk dimasukkan ke riwayat. Citation tidak ikut.
def answer_to_text(answer: Answer) -> str:
    if not answer.found:
        return "Informasi ini tidak ditemukan di paper."
    return "\n".join(claim.text for claim in answer.claims)


# Dipanggil sebelum LLM dipakai.
def format_history(db: Session, session: ChatSession) -> str:
    """Pesan terakhir dari session ini saja, urut dari yang paling lama."""
    query = (
        select(ChatMessage)
        # Baris ini yang mencegah percakapan lain ikut terbaca.
        .where(ChatMessage.session_id == session.id)
        # Ambil dari yang terbaru dulu, supaya limit mengambil pesan terakhir.
        .order_by(ChatMessage.id.desc())
        .limit(HISTORY_MESSAGES)
    )
    # Lalu dibalik, supaya urut dari yang lama ke yang baru. all() = ambil semua hasil.
    messages = reversed(db.scalars(query).all())
    return "\n".join(f"{m.role}: {m.text[:MAX_CHARS_PER_MESSAGE]}" for m in messages)


# Dipanggil setelah jawaban jadi. Kalau LLM gagal, tidak ada yang tersimpan.
def save_turn(
    db: Session, session: ChatSession, question: str, answer: Answer
) -> ChatMessage:
    """Simpan pertanyaan dan jawaban sekaligus, supaya tidak ada yang sendirian."""
    # Pertanyaan pertama dijadikan judul percakapan.
    if not session.messages:
        session.title = question[:200]
    # model_dump() = ubah objek pydantic menjadi dict, supaya bisa disimpan di kolom
    # JSON.
    reply = ChatMessage(
        role="assistant", text=answer_to_text(answer), answer=answer.model_dump()
    )
    session.messages.append(ChatMessage(role="user", text=question))
    session.messages.append(reply)
    db.commit()
    return reply
