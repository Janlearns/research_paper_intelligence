# FILE INI: test untuk kerja sama antar agent.
# CARA BACA: isi pasang_llm(...) adalah jawaban LLM palsu secara berurutan:
# supervisor, lalu agent, lalu verifier.

from app.agents.graph import run_team
from app.agents.summary import SECTION_NAMES
from app.db.models import PaperSummary
from app.llm.gateway import get_gateway
from app.main import app
from tests.test_chat import LOLOS, fakta, tulis_ulang
from tests.test_rag import pasang_llm
from tests.test_retrieval import simpan

# Balasan verifier: klaim nomor 1 tidak didukung sumbernya.
DITOLAK = {"unsupported": [1]}


# **kwargs = tampung parameter tambahan, lalu teruskan ke run_team.
def jalankan(db, index, paper, **kwargs):
    gateway = app.dependency_overrides[get_gateway]()
    return run_team(db, index, gateway, "apa datasetnya?", [paper.id], **kwargs)


# Jawaban pertama salah, ditolak, lalu agent memperbaikinya.
def test_klaim_ditolak_lalu_diperbaiki(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet")
    prompts = pasang_llm(
        tulis_ulang("q", "dataset"),
        fakta("Datasetnya COCO"),
        DITOLAK,
        fakta("Datasetnya ImageNet"),
        LOLOS,
    )
    jawaban = jalankan(db, index, paper)
    assert [c.text for c in jawaban.claims] == ["Datasetnya ImageNet"]
    assert "Datasetnya COCO" in prompts[3]  # agent diberi tahu kesalahannya


# Yang diuji: tidak berputar tanpa akhir. Totalnya harus tepat 5 panggilan LLM.
def test_ditolak_dua_kali_berhenti(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet")
    prompts = pasang_llm(
        tulis_ulang("q", "dataset"), fakta("x"), DITOLAK, fakta("y"), DITOLAK
    )
    assert jalankan(db, index, paper).found is False
    assert len(prompts) == 5


# Satu klaim salah dan satu benar: cukup buang yang salah, tidak perlu mengulang.
def test_klaim_yang_lolos_tetap_dipakai(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet")
    klaim = [{"text": "salah", "sources": [1]}, {"text": "benar", "sources": [1]}]
    prompts = pasang_llm(tulis_ulang("q", "dataset"), {"claims": klaim}, DITOLAK)
    jawaban = jalankan(db, index, paper)
    assert [c.text for c in jawaban.claims] == ["benar"]
    assert len(prompts) == 3


# Yang diuji: tersimpan, bagian kosong tetap muncul, dan ikut terhapus bersama papernya.
def test_ringkasan_disimpan_dan_bagian_kosong_kelihatan(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet", "we propose a method")
    pasang_llm(
        {"claims": [{"heading": "Methodology", "text": "metode", "sources": [1]}]},
        {"claims": [{"heading": "Dataset", "text": "ImageNet", "sources": [2]}]},
        {"claims": []},
        LOLOS,
    )
    url = f"/papers/{paper.id}/summary"
    assert client.get(url).status_code == 404

    ringkasan = client.post(url, json={}).json()
    assert [s["heading"] for s in ringkasan["sections"]] == SECTION_NAMES
    isi = {s["heading"]: s["claims"] for s in ringkasan["sections"]}
    assert isi["Dataset"][0]["citations"]
    assert isi["Limitations"] == []

    assert client.get(url).json() == ringkasan  # dibaca dari database, tanpa LLM
    client.delete(f"/papers/{paper.id}")
    assert db.query(PaperSummary).count() == 0
