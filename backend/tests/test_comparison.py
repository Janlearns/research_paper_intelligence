# FILE INI: test untuk perbandingan antar paper.

# pytest: alat untuk menjalankan test.
import pytest

from app.agents.graph import run_team
from app.agents.supervisor import choose_agent
from app.llm.gateway import get_gateway
from app.main import app
from tests.test_chat import LOLOS
from tests.test_rag import pasang_llm
from tests.test_retrieval import simpan


# Setiap baris di bawah menjadi satu test: (diminta, jumlah paper, hasil yang benar).
@pytest.mark.parametrize(
    ("diminta", "jumlah_paper", "hasil"),
    [
        ("comparison", 1, "research"),
        ("comparison", 2, "comparison"),
        ("summary", 1, "summary"),
        ("summary", 2, "comparison"),
        ("research", 3, "research"),
    ],
)
def test_pilihan_mustahil_diperbaiki(diminta, jumlah_paper, hasil):
    assert choose_agent(diminta, jumlah_paper) == hasil


# Paper dengan teks lebih banyak tidak boleh menutupi paper lainnya.
def test_semua_paper_ikut_dibandingkan(client, db, index):
    # Paper A punya jauh lebih banyak teks soal dataset daripada paper B
    a = simpan(db, index, "a", *[f"dataset number {i} dataset" for i in range(10)])
    # Paper B hanya punya satu chunk, tapi tetap harus ikut di prompt.
    b = simpan(db, index, "b", "we use one small corpus")
    prompts = pasang_llm(
        {"agent": "comparison", "question": "bandingkan", "search_query": "dataset"},
        {"claims": [{"heading": "Differences", "text": "beda", "sources": [1, 2]}]},
        LOLOS,
    )
    gateway = app.dependency_overrides[get_gateway]()
    jawaban = run_team(db, index, gateway, "bandingkan", [a.id, b.id])
    assert 'paper="a"' in prompts[1]
    assert 'paper="b"' in prompts[1]
    assert jawaban.claims[0].heading == "Differences"
