from src.ml.evaluate import ndcg_at_k, precision_at_k, recall_at_k


def test_precision_recall():
    recs, rel = [1, 2, 3, 4], {2, 4, 9}
    assert precision_at_k(recs, rel, 4) == 0.5
    assert abs(recall_at_k(recs, rel, 4) - 2 / 3) < 1e-9


def test_ndcg_perfect_and_zero():
    assert ndcg_at_k([1, 2], {1, 2}, 2) == 1.0
    assert ndcg_at_k([5, 6], {1, 2}, 2) == 0.0
