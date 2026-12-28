"""Skip tests that require profile inputs excluded from the public release."""
import sys
from pathlib import Path
import pytest


def pytest_collection_modifyitems(config, items):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'experiments/persona_live'))
    for item in items:
        if item.get_closest_marker('requires_private_personas'):
            item.add_marker(pytest.mark.skip(reason='Public release excludes private profile inputs'))
