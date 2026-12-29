# FILE INI: comparison agent, membandingkan dua paper atau lebih.

# SystemMessage = aturan main.
# HumanMessage = pesan dari pengguna.
from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.state import TeamState, Tools
from app.rag.prompts import GROUNDING_RULES, format_sources
from app.rag.schemas import Draft
from app.retrieval.retriever import Source, retrieve

# Hal yang dibandingkan. Kunci = judul, isi = kalimat pencariannya.
ASPECTS = {
    "Methodology": "proposed method and approach",
    "Dataset": "datasets used for training and evaluation",
    "Results": "main results and metrics",
    "Limitations": "limitations and future work",
}
MAX_PAPERS = 4  # lebih dari ini prompt-nya melewati batas paket gratis

# f di depan = {", ".join(ASPECTS)} akan diganti dengan daftar judul di atas.
COMPARISON_RULES = f"""\
Compare the papers. Use these headings: {", ".join(ASPECTS)}, Similarities,
Differences.
- Under the first four headings, write separate claims for each paper.
- Start every claim with the paper it is about, using a short title.
- A claim under Similarities or Differences must cite a source from every paper
  it mentions.
- If a paper says nothing about a heading, skip it for that paper.
- Research gaps you infer across the papers go in interpretation."""


def collect_sources(state: TeamState, tools: Tools) -> list[Source]:
    """Cari per paper, supaya paper yang panjang tidak menutupi yang lain."""
    found: dict[str, Source] = {}
    # Tanda * membongkar isinya, jadi: pertanyaan pengguna ditambah 4 kalimat pencarian.
    queries = [state["search_query"], *ASPECTS.values()]
    # Tiga perulangan bertingkat: tiap paper, tiap kalimat pencarian, tiap hasilnya.
    for paper_id in state["paper_ids"][:MAX_PAPERS]:
        for query in queries:
            for source in retrieve(tools.db, tools.index, query, [paper_id], top_k=1):
                found[source.chunk_id] = source
    return list(found.values())


# Agent-nya. Susunannya sama seperti research, hanya cara mencari dan aturannya beda.
def compare(state: TeamState, tools: Tools) -> TeamState:
    attempts = state.get("attempts", 0) + 1
    # Kalau percobaan kedua, pakai sumber yang sudah ada.
    sources = state.get("sources") or collect_sources(state, tools)
    if not sources:
        return {"sources": [], "draft": Draft(claims=[]), "attempts": attempts}

    request = (
        f"{format_sources(sources)}\n\n{COMPARISON_RULES}\n\nQuestion: "
        f"{state['question']}"
    )
    # Tanda := = simpan ke rejected sekaligus cek apakah ada isinya.
    if rejected := state.get("unsupported"):
        request += "\n\nDo not repeat these rejected claims:\n- " + "\n- ".join(
            rejected
        )
    draft, model = tools.gateway.complete_json(
        [SystemMessage(GROUNDING_RULES), HumanMessage(request)], Draft, tools.model
    )
    return {
        "sources": sources,
        "draft": draft,
        "model_used": model,
        "attempts": attempts,
    }
