# FILE INI: inti RAG (Retrieval Augmented Generation).
# ALUR: pertanyaan -> cari chunk -> kirim ke LLM -> nomor sumber diubah jadi citation
# asli.

# logging: bawaan Python untuk mencatat kejadian ke terminal.
import logging

from sqlalchemy.orm import Session

from app.llm.gateway import LLMGateway
from app.rag.prompts import answer_messages
from app.rag.schemas import Answer, Citation, Claim, Draft
from app.retrieval.index import SearchIndex
from app.retrieval.retriever import Source, retrieve

logger = logging.getLogger(__name__)


# Memindahkan data dari Source (hasil pencarian) ke Citation (untuk pengguna).
def to_citation(source: Source) -> Citation:
    return Citation(
        chunk_id=source.chunk_id,
        paper_id=source.paper_id,
        paper_title=source.paper_title,
        page=source.page,
        section=source.section,
        text=source.text,
    )


# Pagar utama terhadap citation palsu. Tidak memanggil LLM sama sekali.
def build_answer(draft: Draft, sources: list[Source], model: str) -> Answer:
    """Ubah nomor sumber jadi citation asli. Klaim tanpa sumber sah dibuang."""
    claims = []
    for claim in draft.claims:
        # {...} membuang nomor kembar, "if 1 <= n <= len" membuang nomor yang tidak ada.
        numbers = sorted({n for n in claim.sources if 1 <= n <= len(sources)})
        if not numbers:
            # Dicatat, supaya kamu tahu kalau modelnya sering mengarang sumber.
            logger.warning("Klaim tanpa sumber dibuang: %s", claim.text[:100])
            continue
        claims.append(
            Claim(
                heading=claim.heading,
                text=claim.text,
                # n - 1 karena nomor sumber mulai dari 1, sedangkan list Python mulai
                # dari 0.
                citations=[to_citation(sources[n - 1]) for n in numbers],
            )
        )
    return Answer(
        # bool(list) = False kalau list-nya kosong.
        found=bool(claims),
        claims=claims,
        # Tanpa fakta, interpretasi cuma jadi karangan
        interpretation=draft.interpretation if claims else "",
        model=model,
    )


# Dipakai endpoint /ask: satu pertanyaan tanpa riwayat percakapan.
def answer_question(
    db: Session,
    index: SearchIndex,
    gateway: LLMGateway,
    question: str,
    paper_ids: list[str],
    model: str | None = None,
    search_query: str | None = None,
) -> Answer:
    sources = retrieve(db, index, search_query or question, paper_ids)
    # Tidak ada sumber = tidak perlu memanggil LLM. Hemat kuota, dan pasti tidak
    # mengarang.
    if not sources:
        return Answer(found=False, claims=[], interpretation="", model="")
    # Draft (tanpa kurung) dikirim sebagai class, supaya gateway tahu bentuk JSON-nya.
    draft, used_model = gateway.complete_json(
        answer_messages(question, sources), Draft, preferred=model
    )
    return build_answer(draft, sources, used_model)
