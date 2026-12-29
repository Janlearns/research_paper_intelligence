# FILE INI: satu pintu untuk semua panggilan LLM, lengkap dengan auto switch.
# ALUR: susun kandidat -> lewati yang sedang istirahat -> panggil -> kalau gagal, catat
# waktu istirahatnya lalu coba kandidat berikutnya -> kalau semua gagal, lempar error.
# KENAPA SATU PINTU: agent tidak perlu tahu soal provider, limit, atau API key.

# json: bawaan Python. Mengubah dict menjadi teks JSON dan sebaliknya.
import json
import logging

# re: bawaan Python untuk mencari pola di teks (regular expression).
import re

# time: bawaan Python untuk urusan waktu.
import time

# Callable = tipe untuk "sesuatu yang bisa dipanggil", yaitu fungsi.
from collections.abc import Callable

# ThreadPoolExecutor = menjalankan fungsi di thread lain, supaya bisa ditinggal kalau
# terlalu lama.
from concurrent.futures import ThreadPoolExecutor

# dataclass = class penyimpan data yang ringkas.
from dataclasses import dataclass

# lru_cache = simpan hasil fungsi, supaya gateway hanya dibuat satu kali.
from functools import lru_cache

# httpx: library untuk request HTTP. Hanya dipakai untuk mengisi error timeout.
import httpx

# openai: library resmi OpenAI. Yang kita pakai hanya jenis-jenis error-nya, karena
# semua provider kita memakai format API yang sama.
import openai

# langchain-core: BaseMessage = induk semua pesan.
# HumanMessage = pesan dari pengguna.
from langchain_core.messages import BaseMessage, HumanMessage

# langchain-openai: ChatOpenAI bisa memanggil semua API berformat OpenAI, bukan cuma
# OpenAI.
from langchain_openai import ChatOpenAI

# BaseModel = bentuk data.
# ValidationError = error kalau datanya tidak sesuai bentuk.
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.llm.providers import Candidate, build_candidates

logger = logging.getLogger(__name__)

DEFAULT_COOLDOWN = 30.0  # detik, untuk gangguan sesaat
BROKEN_COOLDOWN = 3600.0  # detik, untuk key salah, saldo habis, model hilang


# Membuat jenis error sendiri. Mewarisi Exception supaya bisa dipakai dengan
# raise/except.
# Isinya cukup docstring, karena yang penting namanya.
class LLMUnavailable(Exception):
    """Semua kandidat gagal atau sedang diistirahatkan."""


class LLMBadRequest(Exception):
    """Permintaan kita sendiri yang salah, pindah provider tidak akan menolong."""


class InvalidOutput(Exception):
    """Model menjawab, tapi isinya kosong atau bukan JSON yang diminta."""


# Hasil panggilan: teks jawabannya dan model mana yang menjawab.
@dataclass(frozen=True)
class LLMResult:
    text: str
    model_id: str


# Memberi nama pada tipe yang panjang. Dibaca: fungsi yang menerima Candidate dan list
# pesan, lalu mengembalikan str.
CallLLM = Callable[[Candidate, list[BaseMessage]], str]


# Satu-satunya fungsi yang benar-benar memanggil internet.
def call_openai_compatible(candidate: Candidate, messages: list[BaseMessage]) -> str:
    # base_url inilah yang menentukan provider mana yang dipanggil.
    timeout = get_settings().llm_timeout_seconds
    llm = ChatOpenAI(
        model=candidate.model,
        base_url=candidate.base_url,
        api_key=candidate.api_key,
        # temperature = tingkat keacakan. 0 = sekonsisten mungkin, cocok untuk menjawab
        # fakta.
        temperature=0,
        timeout=timeout,
        max_retries=0,  # yang mengatur percobaan ulang adalah gateway
        # OpenAI punya dua jenis API. Provider lain umumnya hanya mendukung yang lama.
        use_responses_api=False,
    )
    # timeout di atas hanya membatasi jeda antar data yang masuk. OpenRouter mengirim
    # spasi terus selama antre, jadi total waktunya harus dibatasi sendiri di sini.
    # shortcut: request yang ditinggal tetap jalan di thread-nya sampai provider
    # menutup koneksi, pindah ke async kalau penggunanya sudah banyak.
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        # invoke = kirim lalu tunggu jawaban. .text = ambil teksnya saja.
        return pool.submit(llm.invoke, messages).result(timeout).text
    except TimeoutError as exc:
        request = httpx.Request("POST", candidate.base_url)
        raise openai.APITimeoutError(request=request) from exc
    finally:
        pool.shutdown(wait=False)


# Menentukan lama istirahat dari jenis error-nya.
def cooldown_for(exc: openai.APIError) -> float:
    """Berapa detik kandidat ini harus istirahat setelah gagal."""
    # isinstance(a, B) = apakah a termasuk jenis B. APIStatusError = server sempat
    # menjawab dengan kode error. Kalau bukan itu, berarti servernya tidak terjangkau.
    if not isinstance(exc, openai.APIStatusError):
        return DEFAULT_COOLDOWN  # timeout atau koneksi putus
    if exc.status_code == 413:
        return 0.0  # teks terlalu besar untuk model ini, bukan modelnya yang rusak
    # 401 key salah, 402 saldo habis, 403 tidak diizinkan, 404 model tidak ada.
    # Semuanya tidak akan sembuh sendiri dalam semenit, jadi istirahatnya lama.
    if exc.status_code in (401, 402, 403, 404):
        return BROKEN_COOLDOWN
    # 429 = terlalu banyak request. Header retry-after berisi berapa detik harus
    # menunggu.
    if exc.status_code == 429:
        try:
            # .get(nama, "") = ambil isinya, atau teks kosong kalau tidak ada.
            # float("") menghasilkan ValueError, yang ditangkap di bawah.
            return float(exc.response.headers.get("retry-after", ""))
        except ValueError:
            return DEFAULT_COOLDOWN
    return DEFAULT_COOLDOWN


# [T: BaseModel] = generic (Python 3.12). T adalah tipe yang belum ditentukan, asal
# turunan BaseModel. Kalau schema-nya Draft, hasilnya juga Draft.
def parse_json[T: BaseModel](text: str, schema: type[T]) -> T:
    """Ambil objek JSON dari jawaban model, walaupun dibungkus ```json."""
    # \{.*\} = dari kurung kurawal pertama sampai terakhir. re.DOTALL = titik juga cocok
    # dengan ganti baris. r"..." = teks mentah, supaya "\" tidak dianggap khusus.
    match = re.search(r"\{.*\}", text, re.DOTALL)
    # Tidak ada JSON sama sekali, misalnya model malah menjawab dengan kalimat biasa.
    if match is None:
        raise InvalidOutput("tidak ada JSON di jawaban")
    try:
        # match.group() = teks yang cocok. model_validate_json = ubah ke objek sekaligus
        # dicek.
        return schema.model_validate_json(match.group())
    except ValidationError as exc:
        # error_count() = jumlah kolom yang salah.
        raise InvalidOutput(f"JSON tidak sesuai: {exc.error_count()} error") from exc


# Dibuat sebagai class karena perlu mengingat sesuatu: siapa yang sedang istirahat.
class LLMGateway:
    # __init__ jalan otomatis saat objek dibuat. Semua isi self.xxx diingat oleh
    # objeknya.
    def __init__(
        self,
        candidates: list[Candidate],
        # Fungsi juga bisa dijadikan nilai. Di test, ini diganti fungsi palsu.
        call_llm: CallLLM = call_openai_compatible,
        # monotonic = jam yang hanya maju, tidak terpengaruh kalau jam komputer diubah.
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.candidates = candidates
        # Nama yang diawali "_" = tanda "ini urusan dalam class, jangan dipakai dari
        # luar".
        self._call_llm = call_llm
        self._clock = clock
        # Catatan istirahat. Contoh: {"groq:model": 1050.0} = istirahat sampai detik
        # 1050.
        self._resting_until: dict[str, float] = {}

    # Kandidat yang tidak ada di catatan dianggap 0.0, jadi selalu tersedia.
    def is_available(self, candidate: Candidate) -> bool:
        return self._clock() >= self._resting_until.get(candidate.id, 0.0)

    # Untuk jawaban berupa teks bebas.
    def complete(
        self, messages: list[BaseMessage], preferred: str | None = None
    ) -> LLMResult:
        """Minta jawaban teks biasa."""
        # _run mengembalikan dua nilai sekaligus, langsung ditampung di dua variabel.
        # lambda text: text = fungsi yang mengembalikan isinya apa adanya.
        text, model_id = self._run(messages, preferred, parse=lambda text: text)
        return LLMResult(text, model_id)

    # Untuk jawaban yang harus berbentuk JSON tertentu. Ini yang dipakai semua agent.
    def complete_json[T: BaseModel](
        self,
        messages: list[BaseMessage],
        schema: type[T],
        preferred: str | None = None,
    ) -> tuple[T, str]:
        """Minta jawaban JSON yang bentuknya sesuai schema."""
        # model_json_schema() = penjelasan bentuk datanya, dibuat otomatis dari class
        # pydantic.
        instruction = HumanMessage(
            "Reply with one JSON object only, no other text. It must match this "
            f"JSON schema:\n{json.dumps(schema.model_json_schema())}"
        )
        return self._run(
            # Tanda * membongkar isi list. Hasilnya list baru: semua pesan lama ditambah
            # instruksi.
            [*messages, instruction],
            preferred,
            parse=lambda text: parse_json(text, schema),
        )

    # Inti auto switch. complete dan complete_json sama-sama lewat sini.
    def _run[T](
        self,
        messages: list[BaseMessage],
        preferred: str | None,
        parse: Callable[[str], T],
    ) -> tuple[T, str]:
        # Kumpulkan alasan gagalnya, untuk ditulis di log kalau semuanya gagal.
        failures = []
        # Coba satu per satu sampai ada yang berhasil.
        for candidate in self._ordered(preferred):
            if not self.is_available(candidate):
                failures.append(f"{candidate.id}: sedang istirahat")
                continue
            # Catat waktu mulai, untuk menghitung lama menjawab.
            started = self._clock()
            try:
                text = self._call_llm(candidate, messages)
                # strip() membuang spasi dan ganti baris. Kalau hasilnya kosong, berarti
                # tidak ada isi.
                if not text.strip():
                    raise InvalidOutput("jawaban kosong")
                result = parse(text)
            # Kesalahan ada di permintaan kita. Provider lain juga akan menolak, jadi
            # berhenti.
            # Harus ditulis sebelum APIError, karena Python memakai except pertama yang
            # cocok.
            except (openai.BadRequestError, openai.UnprocessableEntityError) as exc:
                raise LLMBadRequest(f"{candidate.id}: {exc}") from exc
            # Induk dari semua error API lain: limit, timeout, key salah, server rusak.
            except openai.APIError as exc:
                rest = cooldown_for(exc)
                # Boleh dicoba lagi setelah waktu ini lewat.
                self._resting_until[candidate.id] = self._clock() + rest
                failures.append(f"{candidate.id}: {type(exc).__name__}")
                logger.warning(
                    "%s gagal (%s), istirahat %.0f detik",
                    candidate.id,
                    type(exc).__name__,
                    rest,
                )
            # Modelnya sehat, hanya jawabannya yang jelek. Jadi tidak perlu
            # diistirahatkan.
            except InvalidOutput as exc:
                failures.append(f"{candidate.id}: {exc}")
                logger.warning("%s: %s, coba kandidat lain", candidate.id, exc)
            # else pada try = jalan hanya kalau tidak ada error sama sekali.
            else:
                logger.info(
                    "%s menjawab dalam %.1f detik",
                    candidate.id,
                    self._clock() - started,
                )
                # return langsung menghentikan perulangan, jadi kandidat lain tidak
                # dipanggil.
                return result, candidate.id
        # join = gabungkan isi list dengan pemisah. "or" = kalau hasilnya kosong, pakai
        # yang kanan.
        detail = "; ".join(failures) or "belum ada API key di .env"
        raise LLMUnavailable(detail)

    def _ordered(self, preferred: str | None) -> list[Candidate]:
        """Pilihan pengguna di depan, sisanya jadi cadangan."""
        # sorted mengurutkan memakai nilai dari key. Python menganggap False lebih kecil
        # dari True, jadi kandidat yang cocok (hasilnya False) pindah ke depan. Sisanya
        # tetap urut.
        return sorted(self.candidates, key=lambda c: c.id != preferred)


# Satu gateway untuk seluruh aplikasi. Kalau dibuat baru tiap request, catatan
# istirahatnya akan selalu kosong.
@lru_cache
def get_gateway() -> LLMGateway:
    return LLMGateway(build_candidates(get_settings()))
