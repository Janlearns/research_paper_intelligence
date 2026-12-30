# FILE INI: endpoint untuk membuat dan membaca ringkasan paper.
# Hasilnya disimpan di MySQL, karena membuatnya butuh beberapa panggilan LLM.

# APIRouter = kumpulan endpoint.
# HTTPException = kirim status error.
from fastapi import APIRouter, Depends, HTTPException

# BaseModel = bentuk data yang masuk atau keluar.
from pydantic import BaseModel, Field

from app.agents.graph import run_team
from app.agents.summary import SECTION_NAMES
from app.api.limits import limit_questions
from app.api.llm import GatewayDep
from app.api.papers import DbDep, IndexDep, PaperDep
from app.db.models import PaperSummary
from app.rag.schemas import Answer, Claim

# {paper_id} ada di prefix, jadi berlaku untuk semua endpoint di file ini.
router = APIRouter(prefix="/papers/{paper_id}/summary", tags=["summary"])


# Semua kolomnya punya nilai bawaan, jadi pengguna boleh mengirim {} saja.
class SummaryRequest(BaseModel):
    # Ikut masuk ke prompt, jadi panjangnya dibatasi.
    language: str = Field(default="Indonesian", max_length=30)
    model: str | None = None


# Satu bagian ringkasan, misalnya "Dataset".
class SummarySection(BaseModel):
    heading: str
    claims: list[Claim]  # kosong berarti tidak ditemukan di paper


# Ringkasan lengkap yang dikirim ke frontend.
class SummaryOut(BaseModel):
    sections: list[SummarySection]
    interpretation: str
    model: str


# Mengelompokkan klaim ke bagiannya masing-masing.
def to_summary(answer: Answer) -> SummaryOut:
    """Selalu 9 bagian, supaya yang tidak ditemukan juga kelihatan."""
    return SummaryOut(
        sections=[
            SummarySection(
                heading=name,
                # lower() = jadikan huruf kecil, supaya "dataset" dan "Dataset" dianggap
                # sama.
                claims=[c for c in answer.claims if c.heading.lower() == name.lower()],
            )
            for name in SECTION_NAMES
        ],
        interpretation=answer.interpretation,
        model=answer.model,
    )


# Membaca yang sudah tersimpan. Tidak memakai LLM sama sekali.
@router.get("")
def get_summary(paper: PaperDep) -> SummaryOut:
    if paper.summary is None:
        raise HTTPException(404, "Paper ini belum diringkas")
    # model_validate = ubah dict dari database menjadi objek Answer, sekaligus dicek.
    return to_summary(Answer.model_validate(paper.summary.answer))


# Membuat ringkasan baru, atau menimpa yang lama.
@router.post("", dependencies=[Depends(limit_questions)])
def create_summary(
    body: SummaryRequest,
    paper: PaperDep,
    db: DbDep,
    index: IndexDep,
    gateway: GatewayDep,
) -> SummaryOut:
    request = f"Summarize this paper in {body.language}."
    answer = run_team(
        db,
        index,
        gateway,
        request,
        [paper.id],
        model=body.model,
        # Tugasnya sudah jelas, jadi supervisor dilewati. Hemat satu panggilan LLM.
        assigned={"agent": "summary", "question": request},
    )
    if not answer.found:
        # 502 = layanan yang kita andalkan (LLM) tidak memberi hasil yang bisa dipakai.
        raise HTTPException(502, "Ringkasan tidak berhasil dibuat, coba lagi")
    # Belum ada = buat baris baru. Sudah ada = ganti isinya.
    if paper.summary is None:
        paper.summary = PaperSummary(answer=answer.model_dump())
    else:
        paper.summary.answer = answer.model_dump()
    db.commit()
    return to_summary(answer)
