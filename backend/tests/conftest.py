"""Isolated real SQLite plus fake RAG dependencies for deterministic API tests."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
