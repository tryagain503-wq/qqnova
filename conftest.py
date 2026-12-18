"""Ensure the repository root is on sys.path so tests can import top-level modules.

On Linux CI, pytest does not automatically add the repo root to sys.path the way
Windows does. This conftest inserts the root directory so test modules can import
cv_parser, import_local_cvs, local_cv_ai, candidate_database, etc.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
