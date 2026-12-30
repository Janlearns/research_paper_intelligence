# FILE INI: membatasi pemakaian per hari, supaya kuota API key dan disk tidak dihabiskan
# satu orang.
# KENAPA PER ALAMAT IP: cookie pengunjung bisa dihapus untuk mendapat jatah baru.

# Lock = antrean. Request diproses bersamaan, jadi hitungannya harus bergantian.
# Counter = dictionary khusus menghitung. Yang belum ada dianggap 0.
from collections import Counter

# date = tanggal hari ini.
from datetime import date
from threading import Lock
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.core.config import Settings, get_settings

# shortcut: hitungan ada di memori, jadi kembali nol saat server restart dan hanya benar
# untuk satu proses. Pindahkan ke database kalau server-nya lebih dari satu.
usage: Counter = Counter()
lock = Lock()


def count_usage(kind: str, ip: str, per_ip: int, total: int) -> None:
    """Catat satu pemakaian. Kalau jatah hari ini habis, balas 429."""
    today = date.today()
    with lock:
        # Hitungan kemarin tidak dipakai lagi.
        for key in [key for key in usage if key[0] != today]:
            del usage[key]
        if usage[today, kind, ip] >= per_ip:
            raise HTTPException(429, "Jatahmu hari ini sudah habis, coba lagi besok.")
        if usage[today, kind] >= total:
            raise HTTPException(429, "Kuota website hari ini habis, coba lagi besok.")
        usage[today, kind, ip] += 1
        usage[today, kind] += 1


SettingsDep = Annotated[Settings, Depends(get_settings)]


def limit_questions(request: Request, settings: SettingsDep) -> None:
    count_usage(
        "tanya",
        request.client.host,
        settings.max_questions_per_ip,
        settings.max_questions_total,
    )


def limit_uploads(request: Request, settings: SettingsDep) -> None:
    count_usage(
        "upload",
        request.client.host,
        settings.max_uploads_per_ip,
        settings.max_uploads_total,
    )
