"""Pytest setup shared by every test: fixture plugins and a marker for each test layer."""

from pathlib import Path

pytest_plugins = [
    "fixtures.environment",
    "fixtures.index",
    "fixtures.app",
    "fixtures.accounts",
]

TESTS = Path(__file__).resolve().parent
LAYERS = ("unit", "integration", "e2e")


def pytest_configure(config):
    config.addinivalue_line("filterwarnings", "ignore:Payload indexes have no effect")


def pytest_collection_modifyitems(items):
    for item in items:
        if not item.path.is_relative_to(TESTS):
            continue
        layer = item.path.relative_to(TESTS).parts[0]
        if layer in LAYERS:
            item.add_marker(layer)
