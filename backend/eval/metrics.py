# FILE INI: rumus nilai (metrik) untuk mengukur kualitas aplikasi.
# KENAPA DIPISAH: rumusnya murni hitungan, jadi bisa dites tanpa model dan tanpa
# database.

# dataclass = class penyimpan data yang ringkas.
from dataclasses import dataclass


# Catatan hasil untuk satu pertanyaan.
@dataclass
class Row:
    """Hasil satu pertanyaan. `expected` kosong berarti jawabannya tidak ada."""

    # Halaman yang benar, ditulis manual di questions.json.
    expected: list[int]
    retrieved: list[int]  # halaman, urut dari yang paling mirip
    answered: bool = False
    cited: list[int] | None = None
    claims: int = 0
    # Jumlah klaim yang dinilai juri tidak didukung sumbernya.
    unsupported: int = 0
    seconds: float = 0.0


# Rata-rata. Kalau datanya kosong, hasilnya None supaya tidak membagi dengan nol.
def mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


# Mengukur pencarian saja. Pertanyaan yang jawabannya memang tidak ada tidak ikut
# dihitung.
def retrieval_metrics(rows: list[Row]) -> dict[str, float | None]:
    answerable = [r for r in rows if r.expected]
    ranks = [
        # next(..., None) = ambil yang pertama cocok, atau None. Hasilnya urutan ke
        # berapa halaman yang benar muncul.
        next((i for i, page in enumerate(r.retrieved, 1) if page in r.expected), None)
        for r in answerable
    ]
    return {
        # Berapa bagian pertanyaan yang halaman benarnya masuk 5 besar. float(True) =
        # 1.0.
        "hit_at_5": mean([float(rank is not None) for rank in ranks]),
        # Mean Reciprocal Rank: urutan 1 bernilai 1, urutan 2 bernilai 0.5, dan
        # seterusnya.
        "mrr": mean([1 / rank if rank else 0.0 for rank in ranks]),
    }


# Mengukur jawaban akhir dari tim agent.
def answer_metrics(rows: list[Row]) -> dict[str, float | None]:
    answerable = [r for r in rows if r.expected]
    impossible = [r for r in rows if not r.expected]
    with_citation = [r for r in answerable if r.cited]
    claims = sum(r.claims for r in rows)
    unsupported = sum(r.unsupported for r in rows)
    return {
        "answered_when_possible": mean([float(r.answered) for r in answerable]),
        # Seberapa sering AI jujur bilang "tidak ditemukan" saat memang tidak ada
        # jawabannya.
        "refused_when_impossible": mean([float(not r.answered) for r in impossible]),
        # Tanda & pada set = irisan, yaitu nilai yang ada di keduanya.
        "citation_correct": mean(
            [float(bool(set(r.cited or []) & set(r.expected))) for r in with_citation]
        ),
        # Bagian klaim yang didukung sumbernya. 1.0 = tidak ada yang mengarang menurut
        # juri.
        "faithfulness": round(1 - unsupported / claims, 3) if claims else None,
        "seconds_average": mean([r.seconds for r in rows]),
        "seconds_slowest": round(max((r.seconds for r in rows), default=0), 3),
    }
