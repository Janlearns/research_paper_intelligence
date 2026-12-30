# FILE INI: endpoint tanya jawab sekali jalan, tanpa riwayat.

from fastapi import APIRouter, Depends

# BaseModel = bentuk data.
# Field = aturan panjangnya.
from pydantic import BaseModel, Field

from app.api.guest import GuestDep
from app.api.limits import limit_questions
from app.api.llm import GatewayDep
from app.api.papers import DbDep, IndexDep, own_papers
from app.rag.answer import answer_question
from app.rag.schemas import Answer

# Alamat di file ini diawali /ask.
router = APIRouter(prefix="/ask", tags=["ask"])


# Data yang dikirim pengguna. Kalau melanggar aturan, FastAPI otomatis membalas 422.
class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    paper_ids: list[str] = Field(min_length=1, max_length=10)
    # Kosong = biar gateway yang memilih.
    model: str | None = None


# body dibaca dari JSON. Parameter lain disiapkan oleh Depends.
@router.post("", dependencies=[Depends(limit_questions)])
def ask(
    body: AskRequest,
    db: DbDep,
    index: IndexDep,
    gateway: GatewayDep,
    guest_id: GuestDep,
) -> Answer:
    paper_ids = own_papers(db, guest_id, body.paper_ids)
    return answer_question(db, index, gateway, body.question, paper_ids, body.model)
