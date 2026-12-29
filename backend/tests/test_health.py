# FILE INI: test untuk /health dan pengaturan.
# CARA KERJA PYTEST: setiap fungsi yang namanya diawali "test_" dijalankan otomatis.
# Kalau ada assert yang salah, test-nya gagal.

# pytest: library untuk menjalankan test.
import pytest

# TestClient = "browser palsu". Bisa mengirim request tanpa menyalakan server.
from fastapi.testclient import TestClient

# Error yang muncul kalau data tidak sesuai aturan.
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import app


# Yang diuji: isi jawaban benar-benar diambil dari settings, bukan ditulis mati.
def test_health_memakai_settings():
    # Ganti get_settings dengan fungsi buatan kita, khusus selama test ini.
    # lambda: ... = fungsi pendek satu baris tanpa nama.
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_name="Aplikasi Test", environment="production"
    )
    # finally selalu dijalankan, walaupun baris di dalam try gagal.
    try:
        response = TestClient(app).get("/health")
    finally:
        # Bersihkan penggantinya, supaya test lain tidak ikut terpengaruh.
        app.dependency_overrides.clear()

    # assert = "pastikan ini benar". 200 = kode HTTP untuk berhasil.
    assert response.status_code == 200
    # Ubah jawaban JSON menjadi dict Python, lalu isinya diambil dengan body["nama"].
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"] == "Aplikasi Test"
    assert body["environment"] == "production"


# Yang diuji: nilai yang salah harus ditolak.
def test_environment_ngawur_ditolak():
    # Test ini LULUS kalau error-nya muncul, dan GAGAL kalau tidak ada error.
    with pytest.raises(ValidationError):
        Settings(environment="ngawur")
