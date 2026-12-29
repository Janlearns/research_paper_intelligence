# FILE INI: membuka PDF lalu mengambil teksnya, halaman demi halaman.
# ALUR: isi file (bytes) -> dicek -> dibuka -> teks per halaman -> dibersihkan ->
# ExtractedPdf.

# re: bawaan Python untuk mencari dan mengganti pola teks (regular expression).
import re

# dataclass = class penyimpan data tanpa perlu menulis __init__.
from dataclasses import dataclass

# pymupdf: library pembaca PDF. Dipilih karena cepat, dan memberi tahu ukuran huruf
# serta posisi teks. Itu dibutuhkan untuk menebak judul.
import pymupdf

# Kalau rata-rata hurufnya di bawah ini, kemungkinan besar halamannya hanya gambar.
MIN_CHARS_PER_PAGE = 100
# Tanpa ini "beneﬁt" tersimpan dengan satu huruf gabungan "ﬁ", dan jadi susah dicari
# Flags = kumpulan tombol on/off. "& ~X" artinya: pakai semuanya, tapi matikan X.
TEXT_FLAGS = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES


# Jenis error buatan sendiri, supaya endpoint bisa membedakannya dari error lain.
class PdfError(Exception):
    """PDF tidak bisa diproses. Pesannya aman ditampilkan ke pengguna."""


# Teks satu halaman beserta nomornya. Nomor inilah yang nanti menjadi citation.
@dataclass(frozen=True)
class PageText:
    number: int  # mulai dari 1, sama seperti di pembaca PDF
    text: str


# Hasil akhir file ini: judul dan daftar halaman.
@dataclass(frozen=True)
class ExtractedPdf:
    title: str
    pages: list[PageText]


# Merapikan teks mentah dari PDF.
def clean_text(text: str) -> str:
    # \x00 = karakter kosong yang ditolak database.
    text = text.replace("\x00", "")
    # re.sub(pola, pengganti, teks). \w = huruf atau angka, \n = ganti baris.
    # Tanda kurung menyimpan bagian yang cocok, lalu dipakai lagi lewat \1 dan \2.
    # Jadi "metho-(ganti baris)dology" menjadi "methodology".
    text = re.sub(r"(\w)-\n([a-z])", r"\1\2", text)  # "metho-\ndology"
    # [ \t]+ = satu atau lebih spasi atau tab, diganti satu spasi. strip() = rapikan
    # pinggirnya.
    return re.sub(r"[ \t]+", " ", text).strip()


def guess_title(doc: pymupdf.Document) -> str:
    """Pakai metadata kalau ada, kalau tidak ambil teks terbesar di halaman 1."""
    # "or {}" berjaga-jaga kalau metadata kosong (None), supaya .get tidak error.
    title = (doc.metadata or {}).get("title") or ""
    # Metadata sering berisi nama file, misalnya "paper.dvi". Judul asli biasanya
    # minimal 3 kata.
    if len(title.split()) >= 3:
        # [:500] = ambil 500 huruf pertama saja, sesuai batas kolom di database.
        return title.strip()[:500]

    # Daftar pasangan (ukuran huruf, teks).
    lines: list[tuple[float, str]] = []
    # doc[0] = halaman pertama. Mode "dict" memberi rincian: block berisi line, line
    # berisi span.
    # Span = potongan teks yang jenis dan ukuran hurufnya sama.
    for block in doc[0].get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            # Lewati teks vertikal, misalnya cap arXiv di pinggir halaman
            if line["dir"] != (1.0, 0.0):
                continue
            # Gabungkan semua span menjadi satu baris teks.
            text = "".join(span["text"] for span in line["spans"]).strip()
            if len(text) > 3:
                # max = ambil ukuran huruf paling besar di baris itu.
                size = max(span["size"] for span in line["spans"])
                lines.append((round(size, 1), text))
    if not lines:
        return "Tanpa judul"
    # Tanda _ = nilai yang ada tapi tidak kita pakai.
    biggest = max(size for size, _ in lines)
    # Judul bisa lebih dari satu baris, jadi semua baris berukuran terbesar digabung.
    return " ".join(text for size, text in lines if size == biggest)[:500]


def extract_pdf(data: bytes) -> ExtractedPdf:
    # Semua PDF diawali tulisan %PDF-. Huruf b di depan = data mentah (bytes), bukan
    # teks.
    # Lebih aman daripada mengecek akhiran nama file, karena nama gampang diganti.
    if not data.startswith(b"%PDF-"):
        raise PdfError("File ini bukan PDF.")
    try:
        # stream= membuka langsung dari memori, tanpa menyimpan file dulu.
        doc = pymupdf.open(stream=data, filetype="pdf")
    except pymupdf.FileDataError as exc:
        raise PdfError("PDF rusak dan tidak bisa dibuka.") from exc

    # with = dokumen otomatis ditutup, walaupun terjadi error di dalamnya.
    with doc:
        if doc.needs_pass:
            raise PdfError("PDF dikunci password.")
        if doc.page_count == 0:
            raise PdfError("PDF tidak punya halaman.")
        # List comprehension: satu PageText untuk setiap halaman.
        pages = [
            PageText(number, clean_text(page.get_text(flags=TEXT_FLAGS)))
            # enumerate memberi nomor urut. Angka 1 = mulai dari 1, bukan 0.
            for number, page in enumerate(doc, 1)
        ]
        # Jumlahkan semua huruf, lalu bandingkan dengan batas minimal seluruh dokumen.
        if sum(len(p.text) for p in pages) < MIN_CHARS_PER_PAGE * len(pages):
            raise PdfError(
                "Teks di PDF ini hampir tidak ada. Kemungkinan hasil scan, "
                "dan aplikasi ini belum mendukung OCR."
            )
        return ExtractedPdf(title=guess_title(doc), pages=pages)
