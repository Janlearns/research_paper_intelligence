# FILE INI: menebak setiap baris termasuk section apa (Abstract, Methodology, dan
# lainnya).
# ALUR: teks per halaman -> dibaca baris demi baris -> dikelompokkan jadi Segment.
# KENAPA PAKAI ATURAN, BUKAN AI: gratis, cepat, dan hasilnya selalu sama sehingga bisa
# dites.
# KELEMAHAN: paper dengan format yang tidak biasa bisa meleset.

# re: bawaan Python untuk pola teks.
import re
from dataclasses import dataclass

# PageText = teks satu halaman, hasil dari file extract.py.
from app.pdf.extract import PageText

# Konstanta, supaya tidak ada salah ketik saat dipakai di banyak tempat.
UNKNOWN = "Unknown"
REFERENCES = "References"

# Nama baku di kiri, variasi yang sering muncul di kanan
ALIASES = {
    "Abstract": ["abstract"],
    "Introduction": ["introduction"],
    "Related Work": ["related work", "related works", "literature review"],
    "Background": ["background", "preliminaries"],
    "Methodology": [
        "method",
        "methods",
        "methodology",
        "materials and methods",
        "proposed method",
        "approach",
        "our approach",
        "proposed approach",
    ],
    "Experiments": ["experiments", "experimental setup", "experiment"],
    "Results": ["results", "experimental results", "results and discussion"],
    "Discussion": ["discussion"],
    "Limitations": ["limitations", "limitations and future work"],
    "Conclusion": ["conclusion", "conclusions", "conclusion and future work"],
    REFERENCES: ["references", "bibliography"],
    "Appendix": ["appendix", "appendices", "supplementary material"],
}
# Dict comprehension: membalik ALIASES. Hasilnya {"methods": "Methodology", ...}, jadi
# mencari nama baku cukup satu langkah.
CANONICAL = {alias: name for name, names in ALIASES.items() for alias in names}

# Boleh tanpa nomor walaupun judul lain di paper itu bernomor. "Method" dan
# "Results" tidak termasuk, karena sering muncul sebagai judul kolom tabel.
# {...} tanpa titik dua = set, yaitu kumpulan tanpa urutan. Mengecek "ada di dalamnya?"
# cepat.
OFTEN_UNNUMBERED = {"Abstract", "Limitations", "Conclusion", REFERENCES, "Appendix"}

# Mengubah angka Romawi menjadi angka biasa.
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8}
# re.compile = siapkan pola sekali supaya bisa dipakai berulang.
# ^ = awal baris, $ = akhir baris, \d{1,2} = satu atau dua angka, \s+ = spasi.
# Cocok untuk: "3 Methodology" atau "III. Methodology".
NUMBERED = re.compile(r"^(\d{1,2}|[IVX]{1,4})\.?\s+([A-Z].{2,70})$")
# Baris yang isinya hanya nomor, misalnya "3" atau "A".
NUMBER_ONLY = re.compile(r"^(\d{1,2}|[IVX]{1,4}|A)\.?$")
# Cocok untuk subjudul seperti "3.1 Dataset". (?:...) = kelompok yang tidak perlu
# disimpan.
SUBSECTION = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})+|[A-Z])\.?\s+(.{3,70})$")
# (?i:...) = huruf besar dan kecil dianggap sama. Cocok untuk "Appendix B" atau "A
# Details".
APPENDIX_START = re.compile(r"^(?:(?i:appendix)\b.*|A\.?\s+[A-Z][a-z][^.,\d]{2,60})$")
# Abstrak yang judulnya menyatu dengan isi: "Abstract. We propose ...".
INLINE_ABSTRACT = re.compile(r"^abstract\s*[—–:.-]", re.IGNORECASE)


@dataclass(frozen=True)
class Segment:
    """Teks berurutan dari satu halaman dan satu section."""

    page: int
    section: str
    text: str


# "METHODS." menjadi "methods", lalu dicari nama bakunya. Kalau tidak ada, hasilnya
# None.
def canonical_name(heading: str) -> str | None:
    return CANONICAL.get(heading.strip(" .:").lower())


# Dibuat sebagai class karena harus mengingat section terakhir dan nomor judul terakhir.
class SectionTracker:
    """Membaca baris satu per satu dan mengingat sedang di section mana."""

    def __init__(self) -> None:
        self.section = UNKNOWN
        # Nomor judul terakhir. 0 = belum ada judul bernomor.
        self._last_number = 0

    def feed(self, line: str) -> bool:
        """Kembalikan True kalau baris ini adalah judul section."""
        # match = apakah awal baris cocok dengan pola.
        if INLINE_ABSTRACT.match(line):
            self.section = "Abstract"
            return False  # isi abstraknya ada di baris yang sama

        # Setelah daftar pustaka, kadang masih ada lampiran.
        if self.section == REFERENCES and APPENDIX_START.match(line):
            self.section = "Appendix"
            return True

        # Tanda := menyimpan hasil ke variabel sekaligus mengeceknya, dalam satu baris.
        if name := canonical_name(line):
            # Kalau judul di paper ini bernomor, judul tanpa nomor dicurigai (mungkin
            # isi tabel).
            if self._last_number == 0 or name in OFTEN_UNNUMBERED:
                self.section = name
                return True
            return False

        # match[1] = isi kurung pertama (nomor), match[2] = isi kurung kedua (judul).
        if match := NUMBERED.match(line):
            # Coba sebagai angka Romawi dulu. Kalau bukan, coba angka biasa. Kalau bukan
            # juga, 0.
            number = ROMAN.get(match[1]) or (int(match[1]) if match[1].isdigit() else 0)
            title = match[2].strip()
            # Judul asli selalu berurutan: 1, 2, 3. Isi tabel dan daftar tidak.
            looks_like_title = len(title.split()) <= 8 and not title.endswith(
                (".", ",")
            )
            if number == self._last_number + 1 and looks_like_title:
                self._last_number = number
                # Pakai nama baku kalau dikenal. Kalau tidak, pakai judul aslinya.
                self.section = canonical_name(title) or title
                return True

        # Subjudul hanya dipakai kalau namanya dikenal, misalnya "5.2 Limitations".
        if (match := SUBSECTION.match(line)) and (name := canonical_name(match[1])):
            self.section = name
            return True
        return False


def join_split_headings(lines: list[str]) -> list[str]:
    """PDF sering memisah "3" dan "Methodology" jadi dua baris. Gabungkan lagi."""
    joined: list[str] = []
    for line in lines:
        # joined[-1] = isi terakhir. line[:1].isupper() = huruf pertamanya kapital.
        if joined and NUMBER_ONLY.match(joined[-1]) and line[:1].isupper():
            joined[-1] = f"{joined[-1]} {line}"
        else:
            joined.append(line)
    return joined


# Fungsi utama file ini. Dipanggil oleh ingest.py.
def split_sections(pages: list[PageText]) -> list[Segment]:
    # Satu tracker untuk seluruh paper, supaya section bisa berlanjut ke halaman
    # berikutnya.
    tracker = SectionTracker()
    segments = []
    for page in pages:
        # buffer = tempat menampung baris sebelum dijadikan satu Segment.
        buffer: list[str] = []
        section = tracker.section
        # splitlines() memecah teks per baris. Baris kosong dibuang.
        lines = [line.strip() for line in page.text.splitlines() if line.strip()]
        for line in join_split_headings(lines):
            is_heading = tracker.feed(line)
            # Section berubah, jadi simpan dulu isi yang terkumpul lalu mulai penampung
            # baru.
            if tracker.section != section:
                if buffer:
                    segments.append(Segment(page.number, section, "\n".join(buffer)))
                # Mengisi dua variabel sekaligus dalam satu baris.
                buffer, section = [], tracker.section
            # Judulnya sendiri tidak ikut dimasukkan ke isi.
            if not is_heading:
                buffer.append(line)
        # Halaman habis. Simpan sisanya, karena satu Segment tidak boleh melewati
        # halaman.
        if buffer:
            segments.append(Segment(page.number, section, "\n".join(buffer)))
    return segments
