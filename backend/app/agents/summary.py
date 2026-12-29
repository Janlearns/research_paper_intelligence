# FILE INI: summary agent, membuat ringkasan 9 bagian dari satu paper.
# ALUR: untuk tiap kelompok bagian -> cari chunk -> minta LLM meringkas -> gabungkan
# semuanya.

# SystemMessage = aturan main.
# HumanMessage = pesan dari pengguna.
from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.state import TeamState, Tools
from app.rag.prompts import GROUNDING_RULES, format_sources
from app.rag.schemas import Draft
from app.retrieval.retriever import Source, retrieve

# Judul bagian dan kata pencariannya. Dibagi tiga kelompok supaya satu panggilan
# LLM tidak melewati batas token per menit di paket gratis.
# List berisi 3 dict. Kunci = judul bagian, isi = kalimat yang dipakai untuk mencari.
SECTION_GROUPS = [
    {
        "Research Problem": "problem and motivation addressed by this paper",
        "Research Objectives": "goals and objectives, in this work we propose",
        "Methodology": "proposed method, model architecture and approach",
    },
    {
        "Dataset": "datasets and training data used",
        "Experimental Setup": "experimental setup, hyperparameters, hardware",
        "Main Results": "main results compared with baselines",
    },
    {
        "Limitations": "limitations, weaknesses and failure cases",
        "Research Contributions": "our main contributions",
        "Potential Research Gaps": "future work and open problems",
    },
]
# Perulangan ganda: untuk setiap group, ambil setiap name di dalamnya. Hasilnya 9 judul.
SECTION_NAMES = [name for group in SECTION_GROUPS for name in group]
# 3 bagian x 2 chunk = paling banyak 6 sumber per panggilan LLM.
CHUNKS_PER_SECTION = 2


# language_hint = pertanyaan asli, supaya LLM tahu harus menulis dalam bahasa apa.
def summary_messages(headings: list[str], sources: list[Source], language_hint: str):
    return [
        SystemMessage(GROUNDING_RULES),
        HumanMessage(
            f"{format_sources(sources)}\n\n"
            "Summarize the paper under these headings, 1 to 3 claims each. Use the "
            f"exact heading text in the heading field: {', '.join(headings)}.\n"
            "Skip a heading if the sources say nothing about it. For research gaps, "
            "claims may only repeat gaps or future work stated by the authors; put "
            "gaps you infer yourself in interpretation.\n"
            f"Write in the language of this request: {language_hint}"
        ),
    ]


# Agent-nya. Memanggil LLM sebanyak 3 kali, satu kali per kelompok.
def summarize(state: TeamState, tools: Tools) -> TeamState:
    sources: list[Source] = []
    # Penampung gabungan dari ketiga kelompok.
    merged = Draft(claims=[])
    interpretations = []
    model = ""
    for group in SECTION_GROUPS:
        # Dict dengan kunci chunk_id, supaya chunk yang sama tidak masuk dua kali.
        found: dict[str, Source] = {}
        # values() = isi dict saja (kalimat pencariannya), tanpa kuncinya.
        for query in group.values():
            for source in retrieve(
                tools.db, tools.index, query, state["paper_ids"], CHUNKS_PER_SECTION
            ):
                found[source.chunk_id] = source
        if not found:
            continue

        draft, model = tools.gateway.complete_json(
            # list(dict) = daftar kuncinya, yaitu judul-judul bagian.
            summary_messages(list(group), list(found.values()), state["question"]),
            Draft,
            tools.model,
        )
        # Nomor sumber tiap kelompok mulai dari 1, jadi digeser sebelum digabung
        offset, count = len(sources), len(found)
        for claim in draft.claims:
            # Contoh: kelompok pertama punya 5 sumber, jadi nomor 1 di kelompok kedua
            # menjadi 6.
            claim.sources = [n + offset for n in claim.sources if 1 <= n <= count]
            merged.claims.append(claim)
        # extend = tambahkan semua isi list lain ke ujung list ini.
        sources.extend(found.values())
        if draft.interpretation:
            interpretations.append(draft.interpretation)

    merged.interpretation = "\n".join(interpretations)
    return {
        "sources": sources,
        "draft": merged,
        "model_used": model,
        "attempts": state.get("attempts", 0) + 1,
    }
