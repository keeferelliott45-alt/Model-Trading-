"""Model Explorer page builder (T5.7a, D-048): `python3 paper/explorer/build.py --out <path>/index.html`. One self-contained HTML file, data inlined as JSON, no external files."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from paper.explorer import data as DT  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent / "template.html"


def render(payload: dict) -> str:
    js = json.dumps(payload, separators=(",", ":"), default=float, allow_nan=False).replace("</", "<\\/")
    return TEMPLATE.read_text().replace("__DATA__", js)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--refresh", action="store_true", help="recompute the cached out-of-sample series")
    a = ap.parse_args(argv)
    if a.refresh:
        DT.compute_series(force=True)
    html = render(DT.build_payload())
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print(f"{out} {len(html) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
