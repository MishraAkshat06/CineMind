from src.ranker import hybrid_rank, minmax

W = {"cf": 0.5, "semantic": 0.4, "popularity": 0.1}


def test_minmax_range():
    out = minmax({1: 10, 2: 20, 3: 30})
    assert out[1] == 0.0 and out[3] == 1.0


def test_excludes_seen():
    ranked = hybrid_rank(cf={1: 1.0, 2: 0.5}, weights=W, exclude={1})
    assert [m for m, _ in ranked] == [2]


def test_semantic_mode_uses_semantic_candidates():
    ranked = hybrid_rank(cf={1: 5, 9: 9}, semantic={1: 0.9, 2: 0.8}, weights=W)
    assert {m for m, _ in ranked} == {1, 2}


def test_handles_empty_inputs():
    assert hybrid_rank(weights=W) == []


def test_empty_semantic_dict_returns_empty():
    assert hybrid_rank(cf={1: 0.9}, semantic={}, popularity={1: 4.5}, weights=W) == []


def test_union_candidates_combines_cf_and_semantic():
    ranked = hybrid_rank(
        cf={1: 5.0, 9: 9.0},
        semantic={1: 0.9, 2: 0.8},
        weights=W,
        union_candidates=True,
    )
    assert {m for m, _ in ranked} == {1, 2, 9}
