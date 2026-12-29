# FILE INI: research agent, menjawab pertanyaan spesifik.
# Cara kerjanya sama dengan RAG di Phase 4, hanya dibungkus supaya bisa masuk ke tim.

from app.agents.state import TeamState, Tools
from app.rag.prompts import answer_messages
from app.rag.schemas import Draft
from app.retrieval.retriever import retrieve


def research(state: TeamState, tools: Tools) -> TeamState:
    # get("attempts", 0) = ambil isinya, atau 0 kalau ini percobaan pertama.
    attempts = state.get("attempts", 0) + 1
    # Di percobaan kedua sumbernya sudah ada, jadi tidak perlu mencari lagi.
    sources = state.get("sources") or retrieve(
        tools.db, tools.index, state["search_query"], state["paper_ids"]
    )
    # Tidak ada sumber = kembalikan draft kosong tanpa memanggil LLM.
    if not sources:
        # LangGraph menggabungkan dict ini ke state yang sudah ada.
        return {"sources": [], "draft": Draft(claims=[]), "attempts": attempts}

    # state.get("unsupported") berisi klaim yang tadi ditolak (kosong di percobaan
    # pertama).
    draft, model = tools.gateway.complete_json(
        answer_messages(state["question"], sources, state.get("unsupported")),
        Draft,
        tools.model,
    )
    return {
        "sources": sources,
        "draft": draft,
        "model_used": model,
        "attempts": attempts,
    }
