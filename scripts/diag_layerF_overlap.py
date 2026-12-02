"""D-051 diagnostic: overlap of candidate Layer F event flags with the V3-H10 macro context. No returns, no trial.

Compares the draft PREREG_v4 event flags (E2 GPR shock, E3 VIX/VIX3M inversion; E1 dates are H10's own ev_* flags) with the
H10 context c on the V3 harness evaluation rows. Logit c is fitted on all evaluation rows (in-sample, descriptive only).
Output: reports/diag_layerF_overlap.md
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from connectors import macro_v3 as M  # noqa: E402
from connectors.sources import macro  # noqa: E402
from regime import macro_context as MC  # noqa: E402
from validation import weekly_harness as WH  # noqa: E402

OUT = ROOT / "reports" / "diag_layerF_overlap.md"


def active(trigger: pd.Series, days: int) -> pd.Series:
    """True on the trigger bar and the next days-1 bars."""
    return trigger.astype(float).rolling(days, min_periods=1).max().fillna(0).astype(bool)


def episodes(flag: pd.Series) -> int:
    f = flag.astype(int)
    return int(((f == 1) & (f.shift(1, fill_value=0) == 0)).sum())


def main():
    H = WH.Harness()
    idx, ev = H.C.index, H.ev
    inp = M.macro_inputs(idx)
    c_rules, _ = MC.rules_context(inp, H.names)
    c_logit, _, _ = MC.logit_context(inp, H.C, H.avail, np.arange(H.p0, H.p0 + len(ev)))

    gpr = M.gpr_daily()
    med = gpr.rolling(20, min_periods=20).median()
    mad = (gpr - gpr.rolling(252, min_periods=126).median()).abs().rolling(252, min_periods=126).median()
    s = M.lag_to_index((gpr - med) / mad, M.LAG_GPR, idx)
    e2 = active(s > 2, 5)

    vix = M._snap("vixcls", lambda: macro.fred("VIXCLS").to_frame("v"))["v"]
    vix3m = M._snap("vxvcls", lambda: macro.fred("VXVCLS").to_frame("v"))["v"]
    e3 = (M.lag_to_index(vix, M.LAG_VIX, idx) / M.lag_to_index(vix3m, M.LAG_VIX, idx)) > 1.0

    rows, per = [], {}
    for a in H.names:
        metal = a in MC.METALS
        d2, d3 = (1, 0) if metal else (-1, -1)
        f = (d2 * e2.astype(int) + d3 * e3.astype(int)).clip(-1, 1)
        m = H.avail[a].reindex(ev).fillna(False)
        fa = f.reindex(ev)[m]
        for lab, c in (("rules", c_rules), ("logit", c_logit)):
            ca = c[a].reindex(ev)[m].fillna(0)
            on = fa != 0
            n_on = int(on.sum())
            same = int(((np.sign(ca) == np.sign(fa)) & on).sum())
            opp = int(((np.sign(ca) == -np.sign(fa)) & on & (ca != 0)).sum())
            zero = int((on & (ca == 0)).sum())
            corr = float(np.corrcoef(fa, ca)[0, 1]) if fa.std() > 0 and ca.std() > 0 else float("nan")
            rows.append([a, lab, int(m.sum()), n_on, round(n_on / max(m.sum(), 1) * 100, 1), round(corr, 2),
                         round(same / max(n_on, 1) * 100, 1), round(opp / max(n_on, 1) * 100, 1), round(zero / max(n_on, 1) * 100, 1)])
    E = pd.DataFrame(rows, columns=["asset", "H10 cfg", "rows", "F-active rows", "F-active %", "corr(f,c)",
                                    "same sign %", "opposite %", "c=0 (new info) %"])

    evm = pd.Series(True, index=ev)
    lv = pd.DataFrame({"gpr_shock": e2.reindex(ev).astype(float), "gpr_z": inp["gpr_z"].reindex(ev),
                       "vix_inv": e3.reindex(ev).astype(float), "vix_z": inp["vix_z"].reindex(ev)}).dropna()
    yrs = len(ev) / 252
    stats = {
        "eval rows": f"{ev[0].date()}..{ev[-1].date()} ({len(ev)} rows, {yrs:.1f} y)",
        "E2 GPR-shock episodes / active rows": f"{episodes(e2.reindex(ev).fillna(False))} / {int(e2.reindex(ev).sum())}",
        "E3 VIX/VIX3M>1 episodes / active rows": f"{episodes(e3.reindex(ev).fillna(False))} / {int(e3.reindex(ev).sum())}",
        "E1 FOMC/CPI/NFP": "identical to H10 ev_fomc/ev_cpi/ev_nfp inputs (overlap 100% by construction); earnings not run (EDGAR contact pending)",
        "corr(gpr_shock, gpr_z)": f"{lv['gpr_shock'].corr(lv['gpr_z']):.2f}",
        "corr(vix_inv, vix_z)": f"{lv['vix_inv'].corr(lv['vix_z']):.2f}",
        "share of vix_inv days with vix_z > 1": f"{(lv.loc[lv.vix_inv == 1, 'vix_z'] > 1).mean() * 100:.0f}%",
        "share of gpr_shock days with gpr_z > 1": f"{(lv.loc[lv.gpr_shock == 1, 'gpr_z'] > 1).mean() * 100:.0f}%",
    }
    del evm
    md = ["# Layer F overlap diagnostic (D-051)", "",
          "Research only. No component has passed validation (D-037). Diagnostic only: no returns computed, no trial, N unchanged at 1,244.",
          "Logit c is fitted on all evaluation rows (in-sample), so its overlap is descriptive.", "",
          "## Event counts and level overlap", ""] + [f"- {k}: {v}" for k, v in stats.items()] + \
         ["", "## Per-asset overlap of f (E2+E3) with H10 context c", "", "| " + " | ".join(E.columns) + " |\n|" + "---|" * len(E.columns) + "\n" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in E.itertuples(index=False)), ""]
    OUT.write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
