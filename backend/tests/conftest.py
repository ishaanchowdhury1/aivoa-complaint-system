import os
import sys
from pathlib import Path
from types import SimpleNamespace

# Configure an in-memory SQLite DB and ensure no API key is used before imports.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ.pop("GROQ_API_KEY", None)

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest  # noqa: E402

import database  # noqa: E402

database.init_db()


class FakeLLM:
    """Scripted stand-in for ChatGroq used across offline tests."""

    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        if not self.responses:
            raise AssertionError("FakeLLM ran out of scripted responses")
        item = self.responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return SimpleNamespace(content=item)


@pytest.fixture(autouse=True)
def clean_db():
    """Keep every test isolated with an empty complaints table."""
    database.Base.metadata.drop_all(bind=database.engine)
    database.Base.metadata.create_all(bind=database.engine)
    yield
