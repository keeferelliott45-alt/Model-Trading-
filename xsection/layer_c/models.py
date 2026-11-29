"""LightGBM, CatBoost and MLP with the frozen D-028(3) hyperparameters (no tuning). Callers pass already-subsampled
training rows (every 3rd hour, D-028(1)) and the ranked target."""
from __future__ import annotations

import lightgbm as lgb
import numpy as np

from xsection.layer_c.selection import lgb_params

MODELS = ("lgbm", "catboost", "mlp")
CATBOOST = dict(iterations=400, learning_rate=0.05, depth=6, l2_leaf_reg=10.0, thread_count=4, verbose=0,
                allow_writing_files=False)
MLP = dict(hidden=(128, 64, 32), dropout=0.2, noise_sd=0.1, lr=1e-3, batch=4096, epochs=6, threads=4)


def mlp_loss(pred, y):
    """0.6 * MSE + 0.4 * (1 - Pearson), computed on one batch (torch tensors)."""
    import torch
    mse = torch.mean((pred - y) ** 2)
    pc, yc = pred - pred.mean(), y - y.mean()
    corr = (pc * yc).sum() / (torch.sqrt((pc ** 2).sum() * (yc ** 2).sum()) + 1e-12)
    return 0.6 * mse + 0.4 * (1.0 - corr)


def _fit_lgbm(seed, X, y, Xt):
    m = lgb.LGBMRegressor(**lgb_params(seed, 400))
    m.fit(np.asarray(X, np.float32), np.asarray(y, np.float32))
    return m.predict(np.asarray(Xt, np.float32))


def _fit_catboost(seed, X, y, Xt):
    from catboost import CatBoostRegressor
    m = CatBoostRegressor(random_seed=seed, **CATBOOST)
    m.fit(np.asarray(X, np.float32), np.asarray(y, np.float32))
    return m.predict(np.asarray(Xt, np.float32))


def _fit_mlp(seed, X, y, Xt):
    import torch
    from torch import nn
    torch.set_num_threads(MLP["threads"])
    torch.manual_seed(seed)
    X = np.asarray(X, np.float64)
    mu, sd = np.nanmean(X, axis=0), np.nanstd(X, axis=0)
    mu, sd = np.nan_to_num(mu), np.where(np.nan_to_num(sd) > 0, np.nan_to_num(sd), 1.0)
    prep = lambda a: torch.tensor(np.nan_to_num((np.asarray(a, np.float64) - mu) / sd, nan=0.0), dtype=torch.float32)
    Xtr, Xte = prep(X), prep(Xt)
    ytr = torch.tensor(np.asarray(y, np.float32))
    layers, d = [], Xtr.shape[1]
    for hdim in MLP["hidden"]:
        layers += [nn.Linear(d, hdim), nn.BatchNorm1d(hdim), nn.ReLU(), nn.Dropout(MLP["dropout"])]
        d = hdim
    net = nn.Sequential(*layers, nn.Linear(d, 1))
    opt = torch.optim.Adam(net.parameters(), lr=MLP["lr"])
    gen = torch.Generator().manual_seed(seed)
    n = len(Xtr)
    net.train()
    for _ in range(MLP["epochs"]):
        perm = torch.randperm(n, generator=gen)
        for i in range(0, n, MLP["batch"]):
            b = perm[i:i + MLP["batch"]]
            if len(b) < 2:
                continue
            xb = Xtr[b] + MLP["noise_sd"] * torch.randn(len(b), Xtr.shape[1], generator=gen)  # noise only in training
            loss = mlp_loss(net(xb).squeeze(1), ytr[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        return net(Xte).squeeze(1).numpy()


_FITS = {"lgbm": _fit_lgbm, "catboost": _fit_catboost, "mlp": _fit_mlp}


def fit_predict(model_name: str, seed: int, X_train, y_train, X_test) -> np.ndarray:
    return np.asarray(_FITS[model_name](seed, X_train, y_train, X_test), dtype=np.float64)
