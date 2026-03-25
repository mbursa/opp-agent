"""Runs the notice board agent directly from the local src layout."""

from __future__ import annotations

import oop_agent


if __name__ == "__main__":
    # Delegate all CLI parsing and exit handling to the public package entry function.
    raise SystemExit(oop_agent.run())
