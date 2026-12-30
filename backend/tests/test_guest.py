# FILE INI: test bahwa pengunjung tidak bisa melihat atau mengubah data pengunjung lain.

import hashlib

import pytest

# TestClient = "browser palsu". Tiap TestClient menyimpan cookie-nya sendiri.
from fastapi.testclient import TestClient

from app.api.guest import get_guest_id
from app.db.models import ChatSession, Paper
from app.main import app
from tests.test_rag import pasang_llm
from tests.test_retrieval import simpan


# Dua browser berbeda. Pengunjung a sudah punya satu paper dan satu percakapan.
@pytest.fixture
def dua_pengunjung(client, db, index):
    del app.dependency_overrides[get_guest_id]  # pakai cookie yang asli
    a, b = TestClient(app), TestClient(app)
    a.get("/papers")
    b.get("/papers")
    paper = simpan(db, index, "a", "isi rahasia")
    paper.owner_id = get_owner(a)
    db.commit()
    session = a.post("/sessions", json={"paper_ids": [paper.id]}).json()
    return a, b, paper.id, session["id"]


# Menghitung pemilik dari cookie yang dipegang browser itu.
def get_owner(browser: TestClient) -> str:
    return hashlib.sha256(browser.cookies["guest_id"].encode()).hexdigest()


def test_pemilik_bisa_membuka_datanya(dua_pengunjung):
    a, _, paper_id, session_id = dua_pengunjung
    assert [p["id"] for p in a.get("/papers").json()] == [paper_id]
    assert [s["id"] for s in a.get("/sessions").json()] == [session_id]
    assert a.get("/search", params={"q": "isi", "paper_id": paper_id}).json()


def test_daftar_pengunjung_lain_kosong(dua_pengunjung):
    _, b, _, _ = dua_pengunjung
    assert b.get("/papers").json() == []
    assert b.get("/sessions").json() == []


# Mencoba semua pintu yang menerima ID paper atau percakapan.
def test_pengunjung_lain_ditolak_di_semua_endpoint(dua_pengunjung, db):
    _, b, paper, session = dua_pengunjung
    tanya = {"question": "apa isinya?"}
    for method, url, body in [
        ("GET", f"/papers/{paper}", None),
        ("GET", f"/papers/{paper}/file", None),
        ("GET", f"/papers/{paper}/chunks", None),
        ("POST", f"/papers/{paper}/reindex", None),
        ("DELETE", f"/papers/{paper}", None),
        ("GET", f"/papers/{paper}/summary", None),
        ("POST", f"/papers/{paper}/summary", {}),
        ("POST", "/sessions", {"paper_ids": [paper]}),
        ("GET", f"/sessions/{session}", None),
        ("DELETE", f"/sessions/{session}", None),
        ("POST", f"/sessions/{session}/messages", tanya),
    ]:
        assert b.request(method, url, json=body).status_code == 404, (method, url)
    # Dua endpoint ini tidak menjawab 404, tapi hasilnya harus kosong.
    assert b.get("/search", params={"q": "isi", "paper_id": paper}).json() == []
    pasang_llm()  # gagal kalau LLM sampai dipanggil
    jawaban = b.post("/ask", json={**tanya, "paper_ids": [paper]}).json()
    assert jawaban["found"] is False
    assert db.get(Paper, paper) and db.get(ChatSession, session)


def test_cookie_tidak_bisa_dibaca_javascript(client):
    del app.dependency_overrides[get_guest_id]
    cookie = client.get("/papers").headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
