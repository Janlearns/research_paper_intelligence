# FILE INI: memberi setiap pengunjung ID sendiri lewat cookie, tanpa login.
# ALUR: cookie belum ada -> buat ID acak -> kirim sebagai cookie. Kunjungan berikutnya,
# browser mengirim cookie itu lagi, jadi paper dan percakapannya bisa dikenali.

# hashlib: membuat sidik jari dari sebuah teks.
import hashlib

# secrets: membuat nilai acak yang tidak bisa ditebak. Jangan pakai random untuk ini.
import secrets

# Annotated = tipe ditambah keterangan.
from typing import Annotated

# Cookie = baca nilai dari cookie. Response = jawaban yang akan dikirim.
from fastapi import Cookie, Depends, Response

from app.core.config import Settings, get_settings

COOKIE_AGE = 30 * 24 * 3600  # 30 hari, dalam detik


def get_guest_id(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    guest_id: Annotated[str | None, Cookie()] = None,
) -> str:
    if not guest_id:
        guest_id = secrets.token_urlsafe(32)
    # Dikirim ulang setiap kali, supaya masa berlakunya ikut diperpanjang.
    response.set_cookie(
        "guest_id",
        guest_id,
        max_age=COOKIE_AGE,
        # httponly = tidak bisa dibaca JavaScript, jadi lebih sulit dicuri.
        httponly=True,
        # lax = tidak ikut terkirim kalau website lain yang mengirim POST atau DELETE.
        samesite="lax",
        # secure = hanya dikirim lewat HTTPS. Di komputer sendiri alamatnya masih HTTP.
        secure=settings.frontend_origin.startswith("https://"),
    )
    # Yang masuk database hanya sidik jarinya. Kalau database bocor, isinya tidak bisa
    # dipakai sebagai cookie.
    return hashlib.sha256(guest_id.encode()).hexdigest()


GuestDep = Annotated[str, Depends(get_guest_id)]
