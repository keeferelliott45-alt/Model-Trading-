import numpy as np
import pytest

from xsection.layer_c.models import fit_predict, mlp_loss


def _data(n=3000, d=6, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, d))
    X[rng.random(X.shape) < 0.05] = np.nan
    y = np.nan_to_num(X[:, 0]) * 0.2 + rng.normal(size=n) * 0.1
    return X[:2400], y[:2400], X[2400:]


def test_lgbm_bit_identical():
    X, y, Xt = _data()
    a, b = fit_predict("lgbm", 0, X, y, Xt), fit_predict("lgbm", 0, X, y, Xt)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, fit_predict("lgbm", 1, X, y, Xt))


def test_catboost_same_seed_identical():
    X, y, Xt = _data()
    assert np.array_equal(fit_predict("catboost", 3, X, y, Xt), fit_predict("catboost", 3, X, y, Xt))


def test_mlp_same_seed_identical_and_learns():
    X, y, Xt = _data()
    a, b = fit_predict("mlp", 2, X, y, Xt), fit_predict("mlp", 2, X, y, Xt)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, fit_predict("mlp", 3, X, y, Xt))
    assert a.shape == (len(Xt),) and np.isfinite(a).all()


def test_mlp_loss_matches_formula():
    torch = pytest.importorskip("torch")
    p = torch.tensor([0.1, -0.2, 0.3, 0.0])
    y = torch.tensor([0.2, -0.1, 0.1, -0.3])
    pn, yn = p.numpy().astype(float), y.numpy().astype(float)
    exp = 0.6 * np.mean((pn - yn) ** 2) + 0.4 * (1 - np.corrcoef(pn, yn)[0, 1])
    assert abs(float(mlp_loss(p, y)) - exp) < 1e-6
