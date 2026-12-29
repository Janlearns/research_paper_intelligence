# FILE INI: mengubah error dari dalam aplikasi menjadi jawaban HTTP yang jelas.
# KENAPA: tanpa ini, pengguna hanya melihat "Internal Server Error". Detail teknisnya
# cukup di log, jangan dikirim ke pengguna.

import logging

# Request = data request yang sedang diproses.
from fastapi import FastAPI, Request

# JSONResponse = jawaban JSON yang status code-nya kita tentukan sendiri.
from fastapi.responses import JSONResponse

from app.llm.gateway import LLMBadRequest, LLMUnavailable

logger = logging.getLogger(__name__)


def register_error_handlers(app: FastAPI) -> None:
    """Ubah error internal jadi response HTTP yang jelas untuk pengguna."""

    # Kalau di endpoint mana pun muncul LLMUnavailable, jalankan fungsi di bawah ini.
    @app.exception_handler(LLMUnavailable)
    def llm_unavailable(request: Request, exc: LLMUnavailable) -> JSONResponse:
        logger.error("Semua LLM gagal: %s", exc)
        return JSONResponse(
            {"detail": "Semua model AI sedang tidak tersedia, coba lagi nanti."},
            # 503 = layanan sedang tidak tersedia, coba lagi nanti.
            status_code=503,
        )

    # 502 = kita gagal karena layanan lain yang kita panggil menolak.
    @app.exception_handler(LLMBadRequest)
    def llm_bad_request(request: Request, exc: LLMBadRequest) -> JSONResponse:
        logger.error("Permintaan ditolak LLM: %s", exc)
        return JSONResponse(
            {"detail": "Permintaan ditolak oleh model AI."}, status_code=502
        )
