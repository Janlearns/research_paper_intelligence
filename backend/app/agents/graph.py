# FILE INI: merangkai semua agent menjadi satu tim.
# ALUR: START -> supervisor -> agent terpilih -> verifier -> END (atau balik ke
# supervisor).
# ISTILAH: node = satu langkah kerja. Edge = panah dari satu langkah ke langkah
# berikutnya.

# langgraph: library untuk menyusun alur agent. Dipilih karena alur kita bercabang dan
# bisa berputar balik. START dan END = titik mulai dan titik selesai.
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.comparison import compare
from app.agents.research import research
from app.agents.state import TeamState, Tools
from app.agents.summary import summarize
from app.agents.supervisor import supervise
from app.agents.verifier import verify
from app.llm.gateway import LLMGateway
from app.rag.answer import build_answer
from app.rag.schemas import Answer
from app.retrieval.index import SearchIndex

# Satu kali coba, ditambah satu kali perbaikan.
MAX_ATTEMPTS = 2

# Dict yang isinya fungsi. Menambah agent baru cukup menambah satu isi di sini.
AGENTS = {"research": research, "summary": summarize, "comparison": compare}


# Penentu arah setelah verifier. Mengembalikan nama langkah berikutnya.
def after_verify(state: TeamState) -> str:
    """Ulangi hanya kalau semua klaim ditolak, dan paling banyak satu kali.

    Kalau masih ada klaim yang lolos, itu saja yang ditampilkan. Ringkasan tidak
    diulang karena sekali jalan sudah butuh banyak panggilan LLM.
    """
    # Ada yang ditolak, dan tidak ada satu pun yang tersisa.
    everything_rejected = state["unsupported"] and not state["draft"].claims
    can_retry = state["agent"] != "summary" and state["attempts"] < MAX_ATTEMPTS
    # Bentuk singkat if/else: A if syarat else B.
    return "supervisor" if everything_rejected and can_retry else END


# Hanya menyusun alurnya. Belum ada yang dijalankan di sini.
def build_team(tools: Tools):
    # Beri tahu LangGraph bentuk catatan bersamanya.
    graph = StateGraph(TeamState)
    # LangGraph memanggil node hanya dengan state. lambda dipakai untuk menyelipkan
    # tools.
    graph.add_node("supervisor", lambda state: supervise(state, tools))
    graph.add_node("verifier", lambda state: verify(state, tools))
    for name, agent in AGENTS.items():
        # agent=agent mengunci nilainya, kalau tidak semua node memakai yang terakhir
        graph.add_node(name, lambda state, agent=agent: agent(state, tools))
        # Semua agent spesialis selalu lanjut ke verifier.
        graph.add_edge(name, "verifier")

    graph.add_edge(START, "supervisor")
    # Panah bercabang: tujuannya ditentukan oleh fungsi, di sini isi state["agent"].
    graph.add_conditional_edges("supervisor", lambda s: s["agent"], list(AGENTS))
    graph.add_conditional_edges("verifier", after_verify, ["supervisor", END])
    # compile = periksa rangkaiannya, lalu jadikan siap dijalankan.
    return graph.compile()


# Pintu masuk tim. Dipanggil oleh api/chat.py dan api/summaries.py.
def run_team(
    db: Session,
    index: SearchIndex,
    gateway: LLMGateway,
    message: str,
    paper_ids: list[str],
    history: str = "",
    model: str | None = None,
    assigned: TeamState | None = None,
) -> Answer:
    """Jalankan tim agent. `assigned` dipakai kalau tugasnya sudah pasti."""
    team = build_team(Tools(db, index, gateway, model))
    # invoke = jalankan dari START sampai END, lalu kembalikan state terakhir.
    state: TeamState = team.invoke(
        {
            "user_message": message,
            "history": history,
            "paper_ids": paper_ids,
            # ** membongkar isi dict ke dalam dict baru.
            **(assigned or {}),
        }
    )
    # Langkah terakhir memakai fungsi yang sama dengan Phase 4.
    return build_answer(state["draft"], state["sources"], state.get("model_used", ""))
