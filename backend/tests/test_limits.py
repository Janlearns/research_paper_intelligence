# FILE INI: test batas pemakaian harian dan endpoint yang ditutup di production.

import pytest
from fastapi import HTTPException

from app.api.limits import count_usage, usage
from app.core.config import get_settings


@pytest.fixture(autouse=True)
def kosongkan():
    usage.clear()
    yield
    usage.clear()


def test_satu_ip_habis_ip_lain_masih_bisa():
    count_usage("tanya", "1.1.1.1", per_ip=1, total=10)
    with pytest.raises(HTTPException) as exc:
        count_usage("tanya", "1.1.1.1", per_ip=1, total=10)
    assert exc.value.status_code == 429
    count_usage("tanya", "2.2.2.2", per_ip=1, total=10)


def test_batas_total_berlaku_untuk_semua_ip():
    count_usage("tanya", "1.1.1.1", per_ip=5, total=1)
    with pytest.raises(HTTPException):
        count_usage("tanya", "2.2.2.2", per_ip=5, total=1)
    # Jenis lain punya hitungan sendiri.
    count_usage("upload", "2.2.2.2", per_ip=5, total=1)


# Semua endpoint yang memakai LLM atau disk harus ikut dibatasi.
@pytest.mark.parametrize(
    ("setting", "url"),
    [
        ("max_questions_per_ip", "/ask"),
        ("max_questions_per_ip", "/sessions/x/messages"),
        ("max_questions_per_ip", "/papers/x/summary"),
        ("max_uploads_per_ip", "/papers"),
    ],
)
def test_endpoint_membalas_429(client, monkeypatch, setting, url):
    monkeypatch.setattr(get_settings(), setting, 1)
    assert client.post(url, json={}).status_code != 429
    assert client.post(url, json={}).status_code == 429


def test_llm_test_ditutup_di_production(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert client.post("/llm/test", json={"prompt": "halo"}).status_code == 404
