import os
import shutil
import tempfile

import pytest

_TMP = tempfile.mkdtemp(prefix="adviento-test-")
os.environ["ADVIENTO_DATA_DIR"] = _TMP
os.environ["ADVIENTO_SECRET_KEY"] = "test-secret"
os.environ["ADVIENTO_INVITE_CODE"] = "turron"

from app import config, db  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    if config.DATA_DIR.exists():
        shutil.rmtree(config.DATA_DIR)
    config.DATA_DIR.mkdir(parents=True)
    db.init()
    yield
