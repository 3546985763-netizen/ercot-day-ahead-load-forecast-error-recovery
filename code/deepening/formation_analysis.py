"""Stable entry point for the formation-mechanism analysis.

The implementation lives in :mod:`formation_mechanism`; this wrapper keeps a
short, unambiguous path for the deepening report and reproducibility checks.
"""

from formation_mechanism import main


if __name__ == "__main__":
    main()
