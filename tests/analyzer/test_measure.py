from measure import Score, score


def test_score():
    a, b, c = ("r", ".", "python"), ("r", ".", "ruff"), ("r", "ml", "pytorch")
    assert score({a, b}, {a, c}) == Score(tp=1, fp=1, fn=1, precision=0.5, recall=0.5)


def test_score_without_predictions():
    assert score({("r", ".", "python")}, set()).precision is None
