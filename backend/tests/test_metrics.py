# FILE INI: test untuk rumus metrik, dengan data kecil yang bisa kamu hitung sendiri.

from eval.metrics import Row, answer_metrics, retrieval_metrics


# Ketemu 2 dari 3 = 0.667. MRR = (1 + 0.5 + 0) / 3 = 0.5.
def test_hit_dan_mrr():
    rows = [
        Row(expected=[5], retrieved=[5, 1]),  # urutan pertama
        Row(expected=[7], retrieved=[1, 7]),  # urutan kedua
        Row(expected=[9], retrieved=[1, 2]),  # tidak ketemu
        Row(expected=[], retrieved=[3]),  # tidak ikut dihitung
    ]
    assert retrieval_metrics(rows) == {"hit_at_5": 0.667, "mrr": 0.5}


# 4 klaim dan 1 tidak didukung, jadi faithfulness = 1 - 1/4 = 0.75.
def test_metrik_jawaban():
    rows = [
        Row([5], [5], answered=True, cited=[5, 8], claims=3, unsupported=1, seconds=2),
        Row([7], [7], answered=True, cited=[1], claims=1, seconds=4),
        Row([], [3], answered=False, seconds=3),
        Row([], [3], answered=True, cited=[3], claims=0, seconds=3),
    ]
    assert answer_metrics(rows) == {
        "answered_when_possible": 1.0,
        "refused_when_impossible": 0.5,
        "citation_correct": 0.5,
        "faithfulness": 0.75,
        "seconds_average": 3.0,
        "seconds_slowest": 4,
    }


# Data kosong tidak boleh membuat program membagi dengan nol.
def test_tanpa_data_tidak_error():
    assert retrieval_metrics([]) == {"hit_at_5": None, "mrr": None}
    assert answer_metrics([])["faithfulness"] is None
