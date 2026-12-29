# FILE INI: daftar provider LLM dan model yang bisa dipakai.
# ALUR: .env -> build_candidates() -> list Candidate berurutan -> dipakai gateway.py.
# ISTILAH: provider = perusahaan penyedia API. Model = "otak" yang dipakai menjawab.

# dataclasses: bawaan Python. Membuat class penyimpan data tanpa menulis __init__
# sendiri.
from dataclasses import dataclass

# SecretStr = teks rahasia, tampil sebagai ******** kalau di-print.
from pydantic import SecretStr

from app.core.config import Settings

# Semua alamat ini memakai format API yang sama dengan OpenAI
# Nama huruf besar = kebiasaan untuk nilai tetap (konstanta).
# Bentuknya dict: kunci di kiri (nama provider), isi di kanan (alamat API).
BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "mistral": "https://api.mistral.ai/v1",
}


# frozen=True = setelah dibuat, isinya tidak bisa diubah. Lebih aman karena dipakai
# bersama.
@dataclass(frozen=True)
class Candidate:
    """Satu pasangan provider dan model yang bisa dipanggil."""

    provider: str
    model: str
    base_url: str
    api_key: SecretStr

    # @property membuat fungsi bisa dipanggil seperti data: candidate.id, tanpa kurung.
    @property
    def id(self) -> str:
        # f"..." = teks yang bisa disisipi nilai di dalam {}. self = objek ini sendiri.
        # Contoh hasil: "groq:openai/gpt-oss-120b".
        return f"{self.provider}:{self.model}"


# Contoh: "groq, gemini," menjadi ["groq", "gemini"].
def split_csv(value: str) -> list[str]:
    # Ini list comprehension: membuat list dalam satu baris. Dibaca dari tengah: untuk
    # setiap part hasil pecahan koma, ambil part.strip() (buang spasi di pinggir), kalau
    # tidak kosong.
    return [part.strip() for part in value.split(",") if part.strip()]


def build_candidates(settings: Settings) -> list[Candidate]:
    """Susun daftar kandidat sesuai LLM_ORDER, lewati yang tidak punya key."""
    # Mulai dari list kosong, lalu diisi satu per satu di dalam perulangan.
    candidates = []
    # Urutan perulangan ini menentukan siapa yang dicoba lebih dulu.
    for provider in split_csv(settings.llm_order):
        if provider not in BASE_URLS:
            # Salah ketik nama provider lebih baik langsung ketahuan daripada diam-diam
            # dilewati.
            raise ValueError(f"Provider '{provider}' di LLM_ORDER tidak dikenal")
        # getattr(objek, "nama") = ambil isi objek berdasarkan nama yang berupa teks.
        # Untuk provider "groq", ini sama dengan settings.groq_api_key.
        api_key: SecretStr = getattr(settings, f"{provider}_api_key")
        # get_secret_value() = ambil teks aslinya. Teks kosong dianggap False oleh
        # Python.
        if not api_key.get_secret_value():
            # continue = lewati sisa langkah, lanjut ke provider berikutnya.
            continue
        for model in split_csv(getattr(settings, f"{provider}_models")):
            # append = tambahkan ke ujung list.
            candidates.append(Candidate(provider, model, BASE_URLS[provider], api_key))
    return candidates
