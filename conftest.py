import os

from sbbbattlesim import configure_logging

configure_logging()

# Every fight of these tests is played by the Rust engine (rust/, tests/rust_engine.py), which is the simulator.
# SBB_ENGINE=python: by the Python engine it was ported from.
if os.environ.get('SBB_ENGINE') != 'python':
    from tests import rust_engine

    rust_engine.take_over()
    collect_ignore = rust_engine.ABOUT_PYTHON_FILES

    def pytest_collection_modifyitems(items):
        rust_engine.mark(items)
