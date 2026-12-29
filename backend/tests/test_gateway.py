# FILE INI: test auto switch. Semuanya memakai LLM palsu dan jam palsu, jadi tidak
# memakai kuota, tidak butuh internet, dan selesai dalam sekejap.

# Server HTTP kecil bawaan Python, untuk meniru provider yang jawabannya menetes.
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

# httpx: library untuk request HTTP. Di sini dipakai membuat jawaban error tiruan.
import httpx
import openai
import pytest
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, SecretStr

from app.core.config import Settings
from app.llm import gateway as modul_gateway
from app.llm.gateway import (
    LLMBadRequest,
    LLMGateway,
    LLMUnavailable,
    call_openai_compatible,
)
from app.llm.providers import Candidate, build_candidates

PESAN = [HumanMessage("halo")]


# Fungsi bantu supaya tidak menulis Candidate(...) panjang berulang kali.
def kandidat(nama: str) -> Candidate:
    return Candidate(nama, "m", "http://contoh", SecretStr("rahasia"))


# Membuat error tiruan sesuai kode HTTP-nya.
def error_status(kode: int, headers: dict | None = None) -> openai.APIStatusError:
    response = httpx.Response(
        kode, headers=headers, request=httpx.Request("POST", "http://contoh")
    )
    # Dict yang isinya class. .get(kode, bawaan) memilih class yang sesuai kode.
    kelas = {
        400: openai.BadRequestError,
        401: openai.AuthenticationError,
        429: openai.RateLimitError,
        500: openai.InternalServerError,
    }.get(kode, openai.APIStatusError)
    return kelas("gagal", response=response, body=None)


class LLMPalsu:
    """Pengganti API asli. Isi jawaban per provider: teks, atau error."""

    # **jawaban = tampung semua parameter bernama jadi dict.
    # LLMPalsu(a="x", b="y") menghasilkan {"a": "x", "b": "y"}.
    def __init__(self, **jawaban):
        self.jawaban = jawaban
        # Catatan urutan provider yang dipanggil, untuk dicek di test.
        self.dipanggil = []

    # __call__ membuat objek bisa dipanggil seperti fungsi. Jadi bisa menggantikan
    # call_llm.
    def __call__(self, candidate, messages):
        self.dipanggil.append(candidate.provider)
        hasil = self.jawaban[candidate.provider]
        # Kalau isinya error, lempar. Kalau teks, kembalikan sebagai jawaban.
        if isinstance(hasil, Exception):
            raise hasil
        return hasil


# clock=lambda: 0.0 = jam palsu yang selalu menunjuk detik ke-0.
def buat_gateway(palsu, clock=lambda: 0.0):
    return LLMGateway([kandidat(n) for n in palsu.jawaban], palsu, clock)


# Jalankan test yang sama berkali-kali, sekali untuk setiap kode di dalam list.
# Provider a gagal, jadi yang menjawab harus b.
@pytest.mark.parametrize("kode", [401, 402, 404, 413, 429, 500])
def test_pindah_ke_cadangan(kode):
    palsu = LLMPalsu(a=error_status(kode), b="jawaban b")
    hasil = buat_gateway(palsu).complete(PESAN)
    assert hasil.text == "jawaban b"
    assert hasil.model_id == "b:m"


def test_timeout_juga_pindah():
    timeout = openai.APITimeoutError(httpx.Request("POST", "http://contoh"))
    assert buat_gateway(LLMPalsu(a=timeout, b="ok")).complete(PESAN).text == "ok"


# Provider membalas 200, lalu mengirim spasi terus tanpa pernah selesai. Jeda antar
# kirimannya pendek, jadi yang harus menghentikan adalah batas waktu total.
def test_jawaban_menetes_dihentikan(monkeypatch):
    class Menetes(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            try:
                for _ in range(50):
                    self.wfile.write(b" ")
                    time.sleep(0.1)
            except OSError:
                pass  # klien sudah menutup koneksi

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Menetes)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(
        modul_gateway, "get_settings", lambda: Settings(llm_timeout_seconds=1)
    )
    alamat = f"http://127.0.0.1:{server.server_port}/v1"
    mulai = time.monotonic()
    with pytest.raises(openai.APITimeoutError):
        call_openai_compatible(Candidate("a", "m", alamat, SecretStr("x")), PESAN)
    assert time.monotonic() - mulai < 4
    server.shutdown()


# Yang diuji: provider yang kena limit tidak dicoba lagi sebelum waktunya habis.
def test_provider_kena_limit_diistirahatkan_sesuai_retry_after():
    # Disimpan dalam list supaya isinya bisa diubah dan ikut terbaca oleh lambda.
    waktu = [0.0]
    palsu = LLMPalsu(a=error_status(429, {"retry-after": "10"}), b="ok")
    gateway = buat_gateway(palsu, clock=lambda: waktu[0])

    gateway.complete(PESAN)
    waktu[0] = 9.0
    gateway.complete(PESAN)
    # Panggilan kedua langsung ke b, karena a masih istirahat sampai detik ke-10.
    assert palsu.dipanggil == ["a", "b", "b"]

    waktu[0] = 11.0
    gateway.complete(PESAN)
    # [-2:] = dua isi terakhir. Setelah detik ke-11, a dicoba lagi.
    assert palsu.dipanggil[-2:] == ["a", "b"]


# 400 berarti permintaan kita yang salah, jadi b tidak boleh dipanggil.
def test_request_salah_tidak_pindah():
    palsu = LLMPalsu(a=error_status(400), b="ok")
    with pytest.raises(LLMBadRequest):
        buat_gateway(palsu).complete(PESAN)
    assert palsu.dipanggil == ["a"]


def test_model_pilihan_didahulukan():
    palsu = LLMPalsu(a="dari a", b="dari b")
    assert buat_gateway(palsu).complete(PESAN, preferred="b:m").text == "dari b"


def test_semua_gagal():
    palsu = LLMPalsu(a=error_status(500), b=error_status(429))
    with pytest.raises(LLMUnavailable):
        buat_gateway(palsu).complete(PESAN)


# Bentuk JSON sederhana khusus untuk test ini.
class Kota(BaseModel):
    nama: str


def test_json_rusak_pindah_model():
    palsu = LLMPalsu(a="maaf, aku tidak tahu", b='```json\n{"nama": "Bandung"}\n```')
    kota, model_id = buat_gateway(palsu).complete_json(PESAN, Kota)
    assert kota.nama == "Bandung"
    assert model_id == "b:m"


# _env_file=None = jangan baca .env, supaya hasil test tidak tergantung isi .env-mu.
def test_provider_tanpa_key_dilewati():
    settings = Settings(
        _env_file=None,
        llm_order="groq,mistral",
        groq_models="x",
        mistral_api_key="rahasia",
        mistral_models="m1, m2",
    )
    assert [c.id for c in build_candidates(settings)] == ["mistral:m1", "mistral:m2"]


# Gateway tanpa kandidat pasti gagal. Yang diuji: pengguna mendapat 503, bukan crash.
def test_error_jadi_response_503(client):
    from app.llm.gateway import get_gateway
    from app.main import app

    app.dependency_overrides[get_gateway] = lambda: LLMGateway([])
    response = client.post("/llm/test", json={"prompt": "halo"})
    assert response.status_code == 503
