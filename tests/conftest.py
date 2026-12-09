import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.conversation_manager import ConversationManager  # noqa: E402
from src.route_service import RouteService, TransportData  # noqa: E402
from src.schedule_service import ScheduleService  # noqa: E402


@pytest.fixture(autouse=True)
def demo_clock(monkeypatch):
    # fixed clock -> 'now' / 'next bus' results are reproducible
    monkeypatch.setenv("TRANSPORT_DEMO_NOW", "08:00")
    # tests never call the network: rules mode unless a test injects a FakeLLM
    monkeypatch.setenv("NLU_MODE", "rules")


@pytest.fixture(scope="session")
def data():
    return TransportData()


@pytest.fixture
def routes(data):
    return RouteService(data)


@pytest.fixture
def schedules(data):
    return ScheduleService(data)


@pytest.fixture
def cm(tmp_path):
    return ConversationManager(db_path=tmp_path / "test.db")
