# FILE INI: test untuk percakapan dan memory.

from app.db.models import ChatMessage
from tests.test_rag import pasang_llm
from tests.test_retrieval import simpan


# Fungsi bantu: meniru jawaban LLM saat melengkapi pertanyaan.
def tulis_ulang(question: str, search_query: str) -> dict:
    return {"agent": "research", "question": question, "search_query": search_query}


# Dipakai sebagai balasan LLM untuk verifier.
LOLOS = {"unsupported": []}  # jawaban verifier kalau semua klaim benar


# Fungsi bantu: meniru jawaban LLM yang berisi satu fakta.
def fakta(teks: str) -> dict:
    return {"claims": [{"text": teks, "sources": [1]}]}


# Membuat percakapan lewat API, lalu mengembalikan ID-nya.
def buat_session(client, *paper_ids: str) -> str:
    response = client.post("/sessions", json={"paper_ids": list(paper_ids)})
    assert response.status_code == 201
    return response.json()["id"]


# Mengirim satu pertanyaan ke percakapan.
def kirim(client, session_id: str, question: str):
    return client.post(f"/sessions/{session_id}/messages", json={"question": question})


# Yang diuji: jawaban pertama ikut masuk ke prompt pertanyaan kedua.
def test_pertanyaan_lanjutan_memakai_riwayat(client, db, index):
    paper = simpan(db, index, "a", "the dataset is ImageNet", "it has 1000 classes")
    prompts = pasang_llm(
        tulis_ulang("Dataset apa yang dipakai?", "which dataset"),
        fakta("Datasetnya ImageNet"),
        LOLOS,
        tulis_ulang("Berapa kelas di ImageNet?", "classes"),
        fakta("Ada 1000 kelas"),
        LOLOS,
    )
    session_id = buat_session(client, paper.id)
    kirim(client, session_id, "Dataset apa yang dipakai?")
    kirim(client, session_id, "berapa kelasnya?")

    assert "Datasetnya ImageNet" in prompts[3]
    assert "Berapa kelas di ImageNet?" in prompts[4]

    detail = client.get(f"/sessions/{session_id}").json()
    assert detail["title"] == "Dataset apa yang dipakai?"
    # ["user", "assistant"] * 2 = list yang isinya diulang dua kali.
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"] * 2
    assert detail["messages"][3]["answer"]["claims"][0]["citations"][0]["page"] == 2


# Test terpenting di file ini: isi percakapan A tidak boleh muncul di percakapan B.
def test_dua_session_tidak_bocor(client, db, index):
    a = simpan(db, index, "a", "the dataset is ImageNet")
    b = simpan(db, index, "b", "the dataset is COCO")
    prompts = pasang_llm(
        tulis_ulang("q", "dataset"),
        fakta("rahasia session A"),
        LOLOS,
        tulis_ulang("q", "dataset"),
        fakta("COCO"),
        LOLOS,
    )
    kirim(client, buat_session(client, a.id), "dataset?")
    kirim(client, buat_session(client, b.id), "dataset?")

    prompt_session_b = "\n".join(prompts[3:])
    assert "rahasia session A" not in prompt_session_b
    assert "ImageNet" not in prompt_session_b
    assert "COCO" in prompt_session_b


# LLMGateway([]) = tanpa provider sama sekali, jadi pasti gagal.
def test_llm_gagal_tidak_menyimpan_pesan(client, db, index):
    paper = simpan(db, index, "a", "teks")
    session_id = buat_session(client, paper.id)
    from app.llm.gateway import LLMGateway, get_gateway
    from app.main import app

    app.dependency_overrides[get_gateway] = lambda: LLMGateway([])
    assert kirim(client, session_id, "halo?").status_code == 503
    # Tidak boleh ada pertanyaan yang tersimpan tanpa jawaban.
    assert db.query(ChatMessage).count() == 0


def test_hapus_session(client, db, index):
    paper = simpan(db, index, "a", "teks isi")
    pasang_llm(tulis_ulang("q", "isi"), fakta("isi"), LOLOS)
    session_id = buat_session(client, paper.id)
    kirim(client, session_id, "apa isinya?")
    assert client.delete(f"/sessions/{session_id}").status_code == 204
    assert db.query(ChatMessage).count() == 0


def test_paper_tidak_ada(client):
    response = client.post("/sessions", json={"paper_ids": ["tidak-ada"]})
    assert response.status_code == 404
