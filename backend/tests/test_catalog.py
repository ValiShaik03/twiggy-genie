import os
from pathlib import Path

import pytest

from scripts.seed_catalog import load_catalog, validate


def test_official_catalog():
    path = os.getenv("TWIGGY_DATASET_ZIP")
    if not path:
        pytest.skip("Set TWIGGY_DATASET_ZIP to the official archive path")
    validate(*load_catalog(Path(path)))
