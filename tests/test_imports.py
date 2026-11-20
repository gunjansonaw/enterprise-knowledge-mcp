import importlib

import pytest

MODULES = [
    "clearance.config",
    "clearance.db",
    "clearance.api.main",
    "clearance.knowledge.models",
    "clearance.search.access",
    "clearance.search.bm25",
    "clearance.tools.server",
    "clearance.agent.loop",
    "clearance.agent.citations",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    importlib.import_module(name)
