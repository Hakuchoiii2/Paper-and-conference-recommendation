"""Diagnostic runner for the Conference Recommendation branch (Concat-5-Facets, Single-Facet, Subsampling)."""
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[3]
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from scripts.conference_recommendation.legacy.diagnostics import main

if __name__ == "__main__":
    main()
