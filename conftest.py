import os

from sbbbattlesim import configure_logging

configure_logging()

# SBB_ENGINE=rust: the same tests, with every fight played by the Rust engine (tests/rust_engine.py)
if os.environ.get('SBB_ENGINE') == 'rust':
    from tests import rust_engine

    rust_engine.take_over()
    collect_ignore = rust_engine.ABOUT_PYTHON_FILES

    def pytest_collection_modifyitems(items):
        rust_engine.mark(items)
