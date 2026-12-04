"""Run a course notebook locally, unchanged, cell by cell, and log what happened.

Each code cell runs exactly as written in the Colab notebook. A cell that errors
or times out is recorded and the run continues, the way a user would carry on
to the next cell. Outputs:
  climate/colab/runs/<name>.executed.ipynb   the notebook with fresh outputs
  climate/colab/runs/<name>.cells.csv        one row per code cell: status, seconds, error

The kernel's working folder is climate/colab/runs/<name>_cwd/, so files the
toolkit writes (outputs/, caches) stay out of the repo root.

Usage (from the repo root):
  uv run --project climate python climate/colab/run_notebook.py climate/colab/session1_getting_started.ipynb
"""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

CELL_TIMEOUT_S = 900


def main(path: str) -> None:
    nb_path = Path(path)
    runs = nb_path.parent / "runs"
    cwd = runs / f"{nb_path.stem}_cwd"
    cwd.mkdir(parents=True, exist_ok=True)
    nb = nbformat.read(nb_path, as_version=4)

    log: list[dict] = []
    started: dict[int, float] = {}

    def on_start(cell, cell_index):
        started[cell_index] = time.time()

    def on_executed(cell, cell_index, execute_reply):
        err = next((o for o in cell.get("outputs", []) if o.get("output_type") == "error"), None)
        status = execute_reply["content"].get("status", "")
        log.append({
            "cell": cell_index,
            "first_line": cell.source.strip().splitlines()[0][:80] if cell.source.strip() else "",
            "status": "error" if err or status == "error" else status,
            "seconds": round(time.time() - started.get(cell_index, time.time()), 1),
            "error": f"{err['ename']}: {err['evalue'][:300]}" if err else "",
        })
        print(f"[{cell_index}] {log[-1]['status']:<6} {log[-1]['seconds']:>6}s  {log[-1]['first_line']}", flush=True)

    client = NotebookClient(
        nb, timeout=CELL_TIMEOUT_S, allow_errors=True, interrupt_on_timeout=True,
        kernel_name="era-carob-climate", resources={"metadata": {"path": str(cwd)}},
        on_cell_start=on_start, on_cell_executed=on_executed,
    )
    client.execute()

    nbformat.write(nb, runs / f"{nb_path.stem}.executed.ipynb")
    with open(runs / f"{nb_path.stem}.cells.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cell", "first_line", "status", "seconds", "error"])
        w.writeheader()
        w.writerows(log)


if __name__ == "__main__":
    main(sys.argv[1])
