# FILE INI: supervisor, yaitu agent yang membagi tugas.
# TUGASNYA DUA: memilih agent yang cocok, dan melengkapi pertanyaan lanjutan.
# KENAPA DIGABUNG: supaya cukup satu panggilan LLM, bukan dua.

# logging: bawaan Python untuk mencatat kejadian ke terminal.
import logging

# SystemMessage = aturan main.
# HumanMessage = pesan dari pengguna.
from langchain_core.messages import HumanMessage, SystemMessage

# BaseModel dan Field dipakai menentukan bentuk JSON yang harus dibalas LLM.
from pydantic import BaseModel, Field

from app.agents.state import AgentName, TeamState, Tools

logger = logging.getLogger(__name__)

# Aturan untuk LLM, berisi penjelasan kapan tiap agent dipakai.
RULES = """\
You are the supervisor of a team that works on research papers.
Read the new message and choose one agent:
- "research": answers a specific question.
- "summary": writes a structured summary of a whole paper. Only when the user
  asks for a summary or overview.
- "comparison": compares two or more papers, their methods, datasets or results.

Also rewrite the message so it is complete on its own. Use the conversation only
to resolve words like "it" or "that". Do not answer it and do not add facts."""


# Hasil kerja supervisor. AgentName membuat LLM tidak bisa memilih nama asal-asalan.
class Assignment(BaseModel):
    agent: AgentName
    question: str = Field(
        description="The message made complete on its own, in its original language"
    )
    search_query: str = Field(description="The same request as a short English query")


# Pagar berupa kode biasa. LLM bisa salah pilih, jadi hasilnya diperiksa lagi.
def choose_agent(wanted: AgentName, paper_count: int) -> AgentName:
    """Perbaiki pilihan LLM yang tidak mungkin dikerjakan."""
    if wanted == "comparison" and paper_count < 2:
        return "research"
    if wanted == "summary" and paper_count > 1:
        return "comparison"  # ringkasan 9 bagian hanya untuk satu paper
    return wanted


# Semua agent punya bentuk yang sama: menerima state dan tools, mengembalikan bagian
# state yang berubah saja.
def supervise(state: TeamState, tools: Tools) -> TeamState:
    # "in" pada dict = apakah kuncinya sudah ada.
    if "agent" in state:
        return {}  # tugas sudah dibagi, ini putaran ulang dari verifier

    # state.get('history') or '(empty)' = kalau riwayat kosong, tulis (empty).
    messages = [
        SystemMessage(RULES),
        HumanMessage(
            f"Conversation so far:\n{state.get('history') or '(empty)'}\n\n"
            f"Number of papers: {len(state['paper_ids'])}\n"
            f"New message: {state['user_message']}"
        ),
    ]
    # Tanda _ = nama model yang menjawab, tidak dipakai di sini.
    assignment, _ = tools.gateway.complete_json(messages, Assignment, tools.model)
    agent = choose_agent(assignment.agent, len(state["paper_ids"]))
    # Lihat baris ini di terminal untuk tahu agent mana yang dipilih.
    logger.info("Supervisor memilih agent %s", agent)
    return {
        "agent": agent,
        "question": assignment.question,
        "search_query": assignment.search_query,
    }
