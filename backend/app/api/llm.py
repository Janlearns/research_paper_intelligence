# FILE INI: endpoint untuk melihat daftar model dan mencoba LLM.

# Annotated = tipe ditambah keterangan, di sini keterangan Depends.
from typing import Annotated

# APIRouter = kumpulan endpoint.
# Depends = minta FastAPI menyiapkan nilainya.
from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage

# BaseModel = bentuk data.
# Field = aturan tambahan, misalnya panjang teks.
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.llm.gateway import LLMGateway, get_gateway

# prefix="/llm" = semua alamat di file ini otomatis diawali /llm.
router = APIRouter(prefix="/llm", tags=["llm"])

# Diberi nama supaya endpoint lain cukup menulis "gateway: GatewayDep".
GatewayDep = Annotated[LLMGateway, Depends(get_gateway)]


class ModelInfo(BaseModel):
    id: str
    provider: str
    available: bool


# Bentuk data yang dikirim pengguna. Kalau tidak sesuai, FastAPI otomatis membalas 422.
class TestRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    # Boleh tidak diisi. None artinya biar gateway yang memilih.
    model: str | None = None


class TestResponse(BaseModel):
    text: str
    model: str


# Alamat lengkapnya GET /llm/models. Dipakai pilihan model di frontend.
@router.get("/models")
def list_models(gateway: GatewayDep) -> list[ModelInfo]:
    # List comprehension: buat satu ModelInfo untuk setiap kandidat c.
    return [
        ModelInfo(id=c.id, provider=c.provider, available=gateway.is_available(c))
        for c in gateway.candidates
    ]


# POST dipakai saat mengirim data. Isinya (body) dibaca menjadi TestRequest.
@router.post("/test")
def test_llm(
    body: TestRequest,
    gateway: GatewayDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> TestResponse:
    # Prompt-nya bebas, jadi kalau dibuka ke publik bisa dipakai sebagai LLM gratis.
    if settings.environment == "production":
        raise HTTPException(404, "Not Found")
    result = gateway.complete([HumanMessage(body.prompt)], preferred=body.model)
    return TestResponse(text=result.text, model=result.model_id)
