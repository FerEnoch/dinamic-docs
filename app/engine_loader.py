"""Load the proof engine as a module without touching its validated code."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # repository root
ENGINE_PATH = ROOT / 'proof' / 'run_adjudicacion.py'

_engine = None


def load_engine(path=None):
    global _engine
    if _engine is None or path is not None:
        spec = importlib.util.spec_from_file_location('dinamic_docs_engine', path or ENGINE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if path is None:
            _engine = module
        return module
    return _engine


engine = load_engine()
