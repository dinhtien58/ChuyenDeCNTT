"""Run the existing, source-backed Project 1 evaluation on the SVD lectures.

All evidence is written below evaluation/svd/results. The original course RAG
experiment remains unchanged. The default deliberately uses the native PDF text
layer: the four short pages contain diagrams or short mathematical statements,
so low character count is not evidence that their text layer needs OCR.
"""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    extra = sys.argv[1:]
    sys.argv = [str(ROOT / "scripts/run_experiments.py"),
                "--corpus", str(ROOT / "data/svd_corpus"),
                "--questions", str(ROOT / "evaluation/svd/questions.csv"),
                "--output", str(ROOT / "evaluation/svd/results"),
                "--no-ocr", "--repeats", "3", "--threads", "4", *extra]
    runpy.run_path(str(ROOT / "scripts/run_experiments.py"), run_name="__main__")
