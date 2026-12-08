"""Next scale-up docs to label, shortened for reading (blank lines and phone/fax lines dropped,
55 lines per doc). Wraps next_batch.

Usage (from the project root):
    PYTHONIOENCODING=utf-8 python -m src.extraction.scaleup_batch 20 --shard 0/2   # labeller A
    PYTHONIOENCODING=utf-8 python -m src.extraction.scaleup_batch 20 --shard 1/2   # labeller B
"""

from __future__ import annotations

import os
import re
import subprocess
import sys


def main() -> None:
    n = sys.argv[1] if len(sys.argv) > 1 else "20"
    extra = sys.argv[2:]  # e.g. --shard 0/2
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t = subprocess.run([sys.executable, "-m", "src.extraction.next_batch", n, "--base", "data/scaleup",
                        "--sample", "pool.csv", *extra],
                       capture_output=True, text=True, encoding="utf-8", env=env).stdout
    t = re.sub(r"(\n[ \t]*){3,}", "\n", t)
    out = []
    for d in t.split("=== DOC")[1:]:
        ls = [l for l in d.split("\n")
              if not re.fullmatch(r"\s*(Fax|Tel|Phone|UAN|Email|E-mail|Web|Website|PABX)?[:\s\d\-\+\(\)\.,/]*", l)]
        out.append("=== DOC" + "\n".join(ls[:55]))
    print("\n".join(out))
    print(t.strip().split("\n")[-1])


if __name__ == "__main__":
    main()
