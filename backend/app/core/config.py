# FILE INI: tempat semua pengaturan aplikasi.
# ALUR: file .env -> class Settings (dibaca dan dicek) -> dipakai file lain lewat
# get_settings().
# KENAPA: kalau pengaturan tersebar di banyak file, mengubah satu nilai jadi susah.

# functools: bawaan Python. lru_cache menyimpan hasil fungsi supaya tidak dihitung
# ulang.
from functools import lru_cache

# pathlib: bawaan Python untuk mengurus alamat file. Aman di Windows ("\") dan Linux
# ("/").
from pathlib import Path

# typing: bawaan Python untuk menulis tipe data.
# Literal = nilainya hanya boleh dari daftar ini.
from typing import Literal

# pydantic: library untuk mengecek data.
# Field = aturan tambahan untuk satu kolom.
# SecretStr = teks rahasia yang tidak ikut tercetak di log.
from pydantic import Field, SecretStr

# pydantic-settings: library yang membaca .env lalu mengecek isinya memakai pydantic.
# BaseSettings = class induknya.
# SettingsConfigDict = tempat menulis cara membacanya.
from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py ada di backend/app/core/, jadi parents[2] = folder backend/
# __file__ = alamat file ini. resolve() = jadikan alamat lengkap. parents[2] = naik ke
# folder ketiga di atasnya, karena hitungan Python mulai dari 0: core, app, backend.
# Kenapa tidak ditulis ".env" saja? Karena hasilnya akan tergantung dari folder mana
# kamu menjalankan perintahnya.
BACKEND_DIR = Path(__file__).resolve().parents[2]


# class = cetakan untuk membuat objek. (BaseSettings) artinya Settings mewarisi semua
# kemampuan BaseSettings, termasuk membaca .env.
class Settings(BaseSettings):
    """Semua konfigurasi aplikasi, dibaca dari environment variable atau .env."""

    # Nama model_config sudah ditentukan pydantic, jadi tidak boleh diganti.
    model_config = SettingsConfigDict(
        # Tanda "/" pada Path bukan pembagian, tapi menyambung alamat folder dan nama
        # file.
        env_file=BACKEND_DIR / ".env",
        # utf-8 = cara menyimpan huruf yang mendukung semua bahasa.
        env_file_encoding="utf-8",
        # Kalau di .env ada nama yang tidak dikenal, abaikan saja, jangan error.
        extra="ignore",
    )

    # Bentuknya: nama: tipe = nilai_bawaan. Nama app_name otomatis dicocokkan dengan
    # APP_NAME di .env, huruf besar kecil tidak masalah.
    app_name: str = "Research Paper Summarizer"
    app_version: str = "0.1.0"
    # Kalau diisi selain dua pilihan ini, server langsung gagal nyala dengan pesan
    # jelas.
    environment: Literal["development", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Sengaja tanpa default: kalau lupa diisi, server langsung gagal nyala
    database_url: str

    # Alamat frontend yang boleh memanggil API ini dari browser
    # Dipakai CORSMiddleware di main.py.
    frontend_origin: str = "http://localhost:3000"

    # Tempat menyimpan PDF yang di-upload dan file ChromaDB.
    data_dir: Path = BACKEND_DIR / "data"
    # gt=0 artinya "greater than 0", jadi 0 dan angka minus ditolak.
    max_upload_mb: int = Field(default=20, gt=0)
    # Batas pemakaian per hari, dipakai app/api/limits.py. Ringkasan dihitung satu
    # pertanyaan.
    max_questions_per_ip: int = Field(default=50, gt=0)
    max_questions_total: int = Field(default=200, gt=0)
    max_uploads_per_ip: int = Field(default=10, gt=0)
    max_uploads_total: int = Field(default=50, gt=0)
    # Dipakai dua kali: menghitung token (chunking.py) dan membuat vektor (embedder.py).
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Urutan provider, dipisah koma. Dipecah jadi list di llm/providers.py.
    llm_order: str = "groq,openrouter,gemini,mistral"
    # float = angka yang boleh punya koma, misalnya 0.5.
    llm_timeout_seconds: float = 60

    # SecretStr membuat key tampil sebagai ******** kalau tidak sengaja di-print
    groq_api_key: SecretStr = SecretStr("")
    groq_models: str = ""
    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_models: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    gemini_models: str = ""
    mistral_api_key: SecretStr = SecretStr("")
    mistral_models: str = ""


# Tanda @ disebut decorator: menempelkan kemampuan tambahan ke fungsi di bawahnya.
# Dengan lru_cache, .env hanya dibaca satu kali walaupun fungsi ini dipanggil ribuan
# kali.
# "-> Settings" artinya fungsi ini mengembalikan objek bertipe Settings.
@lru_cache
def get_settings() -> Settings:
    """Baca konfigurasi sekali saja, lalu pakai objek yang sama terus."""
    # Tanda kurung () setelah nama class = buat objek baru dari cetakan itu.
    return Settings()
