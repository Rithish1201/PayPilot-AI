"""Pytest configuration for test suite isolation."""

import os
import sys

# Set test database path before database module is imported
TEST_DB_PATH = os.path.join(os.path.dirname(__file__), "test_paypilot.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
