# FILE INI: bentuk semua tabel database, ditulis sebagai class Python.
# ISTILAH: ORM (Object Relational Mapper) = satu class mewakili satu tabel, satu objek
# mewakili satu baris. Jadi kita tidak perlu menulis SQL untuk hal biasa.

# datetime: bawaan Python untuk tanggal dan jam.
# UTC = zona waktu acuan dunia.
from datetime import UTC, datetime

# uuid: bawaan Python. uuid4() membuat ID acak yang praktis tidak mungkin kembar.
from uuid import uuid4

# sqlalchemy: library database.
# String = teks pendek dengan batas panjang.
# Text = teks panjang.
# ForeignKey = kolom yang menunjuk ke tabel lain.
# JSON = kolom yang bisa menyimpan list atau dict.
# UniqueConstraint = gabungan beberapa kolom tidak boleh kembar.
from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint

# DeclarativeBase = induk semua tabel.
# Mapped = tipe isi kolom.
# mapped_column = aturan kolom.
# relationship = hubungan antar tabel.
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# .hex mengubah ID menjadi 32 huruf dan angka tanpa tanda strip.
def new_id() -> str:
    return uuid4().hex


# now(UTC) = waktu sekarang. replace(tzinfo=None) = buang keterangan zona waktunya.
# microsecond=0 = buang pecahan detik, karena DATETIME di MySQL tidak menyimpannya.
def utc_now() -> datetime:
    # MySQL DATETIME tidak menyimpan zona waktu, jadi kita selalu simpan UTC
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


# Semua tabel mewarisi Base, supaya init_db() tahu tabel apa saja yang harus dibuat.
class Base(DeclarativeBase):
    """Induk semua tabel."""


# Tabel papers: satu baris untuk satu PDF.
class Paper(Base):
    # Nama tabel yang akan muncul di HeidiSQL.
    __tablename__ = "papers"
    # Satu pengunjung tidak bisa menyimpan file yang sama dua kali. Pengunjung lain boleh.
    __table_args__ = (UniqueConstraint("owner_id", "sha256"),)

    # primary_key = penanda unik tiap baris. default=new_id ditulis tanpa kurung, karena
    # yang diserahkan adalah fungsinya. SQLAlchemy yang memanggilnya setiap ada baris
    # baru.
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(500))
    filename: Mapped[str] = mapped_column(String(255))
    # Pengunjung yang meng-upload, dari app/api/guest.py. Kosong = data lama.
    owner_id: Mapped[str] = mapped_column(String(64), default="")
    # Sidik jari isi file.
    sha256: Mapped[str] = mapped_column(String(64))
    # Mapped[int] otomatis menjadi kolom INTEGER.
    page_count: Mapped[int] = mapped_column(default=0)
    # Tahap pemrosesan: processing -> ready, atau failed kalau gagal.
    status: Mapped[str] = mapped_column(String(20), default="processing")
    # "str | None" artinya boleh teks, boleh kosong (NULL di database).
    error: Mapped[str | None] = mapped_column(Text, default=None)
    # Diisi otomatis dengan waktu saat baris dibuat.
    created_at: Mapped[datetime] = mapped_column(default=utc_now)

    # Bukan kolom, tapi jalan pintas: paper.chunks langsung berisi semua chunk miliknya.
    # "Chunk" ditulis dalam kutip karena class-nya baru dibuat di bawah.
    # back_populates = dua arah: paper.chunks dan chunk.paper selalu cocok.
    # cascade "all, delete-orphan" = kalau paper dihapus, chunk-nya ikut terhapus.
    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )
    # Satu paper punya paling banyak satu ringkasan. None = belum diringkas.
    summary: Mapped["PaperSummary | None"] = relationship(cascade="all, delete-orphan")


# Tabel chunks: satu baris untuk satu potongan teks.
class Chunk(Base):
    """Potongan induk sekitar 500 token. Teks inilah yang dibaca LLM."""

    __tablename__ = "chunks"

    # Bentuknya "idpaper-nomor", contoh: 836d...a9-12.
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    # ForeignKey = isinya harus id yang ada di tabel papers.
    # index=True = buat daftar isi di database, supaya mencari berdasarkan paper_id
    # cepat.
    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id"), index=True)
    # Urutan chunk di dalam paper, mulai dari 0.
    position: Mapped[int]
    # Halaman asal. Inilah sumber nomor halaman di citation.
    page: Mapped[int]
    section: Mapped[str] = mapped_column(String(100))
    text: Mapped[str] = mapped_column(Text)
    # Jumlah token, supaya bisa dicek ukurannya tidak lewat batas.
    token_count: Mapped[int]

    paper: Mapped[Paper] = relationship(back_populates="chunks")


# Tabel paper_summaries: menyimpan ringkasan yang sudah jadi.
class PaperSummary(Base):
    """Ringkasan disimpan supaya tidak menghabiskan kuota setiap kali dibuka."""

    __tablename__ = "paper_summaries"

    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id"), primary_key=True)
    # Seluruh ringkasan disimpan sebagai JSON, karena selalu dibaca utuh sekaligus.
    answer: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


# Tabel chat_sessions: satu baris untuk satu percakapan.
class ChatSession(Base):
    """Satu percakapan. Daftar papernya tetap sejak percakapan dibuat."""

    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    # Pengunjung yang membuat percakapan ini.
    owner_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    title: Mapped[str] = mapped_column(String(200), default="Percakapan baru")
    # Daftar ID paper yang boleh dipakai untuk menjawab di percakapan ini.
    paper_ids: Mapped[list[str]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)

    # order_by = pesannya selalu urut dari yang paling lama.
    messages: Mapped[list["ChatMessage"]] = relationship(
        cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


# Tabel chat_messages: satu baris untuk satu pesan.
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    # ID berupa angka yang naik otomatis: 1, 2, 3. Jadi urutannya juga urutan waktu.
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("chat_sessions.id"), index=True)
    role: Mapped[str] = mapped_column(String(10))  # "user" atau "assistant"
    text: Mapped[str] = mapped_column(Text)
    # Jawaban lengkap dengan citation. Kosong untuk pesan dari pengguna.
    answer: Mapped[dict | None] = mapped_column(JSON, default=None)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
