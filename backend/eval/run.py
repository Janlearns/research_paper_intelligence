"""Ukur kualitas pencarian dan jawaban.

uv run python -m eval.run                       hanya pencarian, tanpa LLM
uv run python -m eval.run --answers             termasuk jawaban tim agent
uv run python -m eval.run --answers --model X --judge Y
"""

# argparse: bawaan Python untuk membaca pilihan di perintah, seperti --answers.
import argparse

# json: membaca soal dan menulis laporan.
import json

# time: mengukur lama menjawab, dan memberi jeda.
import time

# datetime: tanggal untuk nama file laporan.
from datetime import datetime

# pathlib: mengurus alamat file.
from pathlib import Path

# psutil: library untuk melihat pemakaian memory. Bawaan Python tidak punya cara yang
# sama di Windows dan Linux.
import psutil

# select = query SELECT.
from sqlalchemy import select

from app.agents.graph import run_team
from app.agents.state import Tools
from app.agents.verifier import BATCH_SIZE, check_batch
from app.core.config import get_settings
from app.db.models import Paper
from app.db.session import SessionLocal
from app.llm.gateway import get_gateway
from app.rag.schemas import Answer, DraftClaim
from app.retrieval.index import get_index
from app.retrieval.retriever import Source, retrieve
from eval.metrics import Row, answer_metrics, retrieval_metrics

# Folder tempat file ini berada.
EVAL_DIR = Path(__file__).parent


# Memakai ulang fungsi verifier, supaya cara menilainya sama.
def count_unsupported(answer: Answer, tools: Tools) -> int:
    """Minta juri memeriksa ulang jawaban akhir terhadap kutipannya."""
    # Kunci dict tidak bisa kembar, jadi kutipan yang sama hanya dikirim sekali.
    citations = {c.chunk_id: c for claim in answer.claims for c in claim.citations}
    number = {chunk_id: i for i, chunk_id in enumerate(citations, 1)}
    # ** membongkar dict menjadi parameter bernama.
    sources = [Source(**c.model_dump(), score=0.0) for c in citations.values()]
    claims = [
        DraftClaim(text=c.text, sources=[number[s.chunk_id] for s in c.citations])
        for c in answer.claims
    ]
    # Bagi klaim per 5, sama seperti di verifier.
    batches = [claims[i : i + BATCH_SIZE] for i in range(0, len(claims), BATCH_SIZE)]
    return sum(len(check_batch(batch, sources, tools)) for batch in batches)


# Isi utama program: baca pilihan, jalankan semua soal, tulis laporan.
def main() -> None:
    parser = argparse.ArgumentParser()
    # store_true = kalau --answers ditulis nilainya True, kalau tidak False.
    parser.add_argument("--answers", action="store_true")
    parser.add_argument(
        "--model", help="model penjawab, contoh groq:openai/gpt-oss-20b"
    )
    parser.add_argument("--judge", help="model juri, sebaiknya beda dari penjawab")
    parser.add_argument("--delay", type=float, default=0, help="jeda detik antar soal")
    # Hasilnya dibaca dengan args.answers, args.model, dan seterusnya.
    args = parser.parse_args()

    # read_text = baca file jadi teks. json.loads = ubah teks JSON menjadi list.
    questions = json.loads((EVAL_DIR / "questions.json").read_text("utf-8"))
    index, gateway = get_index(), get_gateway()
    rows, details = [], []
    # Di luar FastAPI tidak ada Depends, jadi session dibuka sendiri.
    with SessionLocal() as db:
        for item in questions:
            # startswith = judulnya diawali teks ini.
            query = select(Paper).where(Paper.title.startswith(item["paper"]))
            paper = db.scalar(query)
            if paper is None:
                # SystemExit = hentikan program sambil menampilkan pesan.
                raise SystemExit(f"Upload dulu paper '{item['paper']}'")

            sources = retrieve(db, index, item["question"], [paper.id])
            row = Row(item["pages"], [s.page for s in sources])
            # Gabungkan isi soal dengan hasil pencariannya.
            detail = {**item, "retrieved": row.retrieved}
            if args.answers:
                # perf_counter = jam presisi untuk mengukur lama proses.
                started = time.perf_counter()
                answer = run_team(
                    db, index, gateway, item["question"], [paper.id], model=args.model
                )
                row.seconds = time.perf_counter() - started
                row.answered = answer.found
                row.cited = [c.page for cl in answer.claims for c in cl.citations]
                row.claims = len(answer.claims)
                # Juri memakai model yang berbeda kalau --judge diisi.
                judge = Tools(db, index, gateway, args.judge)
                row.unsupported = count_unsupported(answer, judge)
                # |= pada dict = tambahkan isi dict lain ke dict ini.
                detail |= {"answer": answer.model_dump(), "seconds": row.seconds}
                time.sleep(args.delay)
            rows.append(row)
            details.append(detail)
            found = set(row.retrieved) & set(row.expected)
            # Tanda di terminal: "-" tidak ada jawabannya, "ya" ketemu, "TIDAK"
            # terlewat.
            mark = "-" if not row.expected else "ya" if found else "TIDAK"
            # :>5 = rata kanan dengan lebar 5 huruf, supaya kolomnya sejajar.
            print(f"[{mark:>5}] {item['question']}")

    # rss = memory yang sedang dipakai, dalam byte. Dibagi 1024**2 (pangkat dua) jadi
    # MB.
    memory = psutil.Process().memory_info().rss / 1024**2
    metrics = retrieval_metrics(rows) | {"memory_mb": round(memory)}
    if args.answers:
        metrics |= answer_metrics(rows)
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "embedding_model": get_settings().embedding_model,
        "model": args.model,
        "judge": args.judge,
        "metrics": metrics,
        "details": details,
    }
    # Nama file dari waktu sekarang, supaya laporan lama tidak tertimpa.
    path = EVAL_DIR / "results" / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    path.parent.mkdir(exist_ok=True)
    # indent=2 = rapi menjorok 2 spasi. ensure_ascii=False = huruf khusus ditulis apa
    # adanya.
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(metrics, indent=2))
    print(f"Laporan lengkap: {path}")


# Jalankan main() hanya kalau file ini dijalankan langsung, bukan saat di-import.
if __name__ == "__main__":
    main()
