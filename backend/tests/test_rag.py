# FILE INI: test untuk jawaban dan citation, memakai LLM palsu yang jawabannya kita
# atur.

# json.dumps = ubah dict menjadi teks JSON, meniru balasan LLM.
import json

import pytest
from pydantic import SecretStr

from app.llm.gateway import LLMGateway, get_gateway
from app.llm.providers import Candidate
from app.main import app
from app.rag.answer import build_answer
from app.rag.prompts import format_sources
from app.rag.schemas import Draft, DraftClaim
from app.retrieval.retriever import Source
from tests.test_retrieval import simpan


# Fungsi bantu: membuat Source contoh di halaman tertentu.
def sumber(page: int) -> Source:
    return Source(f"c{page}", "p", "Judul", page, "Results", f"isi {page}", 0.9)


# Fungsi bantu: membuat jawaban LLM contoh. Setelah tanda *nomor, parameter
# interpretation hanya bisa diisi dengan menyebut namanya.
def draft(*nomor: int, interpretation: str = "") -> Draft:
    claim = DraftClaim(text="fakta", sources=list(nomor))
    return Draft(claims=[claim], interpretation=interpretation)


# Nomor 2 muncul dua kali, tapi hasilnya hanya boleh satu citation per sumber.
def test_halaman_diambil_dari_metadata():
    jawaban = build_answer(draft(2, 1, 2), [sumber(3), sumber(7)], "m")
    assert [c.page for c in jawaban.claims[0].citations] == [3, 7]


# Dijalankan empat kali: tanpa sumber, nomor 0, nomor yang tidak ada, dan nomor minus.
@pytest.mark.parametrize("nomor", [[], [0], [99], [-1]])
def test_klaim_dengan_sumber_palsu_dibuang(nomor):
    jawaban = build_answer(draft(*nomor, interpretation="opini"), [sumber(3)], "m")
    assert not jawaban.found
    assert jawaban.claims == []
    assert jawaban.interpretation == ""


def test_sumber_diberi_nomor_mulai_dari_satu():
    teks = format_sources([sumber(3), sumber(7)])
    assert '<source number="1" paper="Judul" page="3"' in teks
    assert '<source number="2" paper="Judul" page="7"' in teks


def pasang_llm(*jawaban: dict):
    """LLM palsu yang membalas berurutan. Mengembalikan daftar prompt yang masuk."""
    # Jawaban diambil satu per satu dari depan setiap LLM dipanggil.
    antrean = list(jawaban)
    # Catatan semua prompt yang masuk, untuk dicek di test.
    prompts = []

    def call(candidate, messages):
        prompts.append("\n".join(m.text for m in messages))
        # pop(0) = ambil lalu hapus isi pertama.
        return json.dumps(antrean.pop(0))

    kandidat = Candidate("palsu", "m", "http://contoh", SecretStr("x"))
    gateway = LLMGateway([kandidat], call)
    app.dependency_overrides[get_gateway] = lambda: gateway
    return prompts


# Test paling lengkap: dari request HTTP sampai jawaban JSON.
def test_ask_dari_ujung_ke_ujung(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet")
    prompts = pasang_llm({"claims": [{"text": "ImageNet", "sources": [1]}]})
    response = client.post(
        "/ask", json={"question": "which dataset", "paper_ids": [paper.id]}
    )
    jawaban = response.json()
    assert jawaban["found"]
    assert jawaban["claims"][0]["citations"][0]["page"] == 1
    assert jawaban["model"] == "palsu:m"
    assert "the dataset is ImageNet" in prompts[0]


# Yang diuji: tanpa fakta, interpretasi "mungkin COCO" juga harus ikut dibuang.
def test_tidak_ditemukan(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet")
    pasang_llm({"claims": [], "interpretation": "mungkin COCO"})
    body = {"question": "who funded it", "paper_ids": [paper.id]}
    jawaban = client.post("/ask", json=body).json()
    assert jawaban == {
        "found": False,
        "claims": [],
        "interpretation": "",
        "model": "palsu:m",
    }


def test_paper_tidak_ada_llm_tidak_dipanggil(client):
    prompts = pasang_llm()
    body = {"question": "apa ini", "paper_ids": ["tidak-ada"]}
    assert client.post("/ask", json=body).json()["found"] is False
    assert prompts == []
