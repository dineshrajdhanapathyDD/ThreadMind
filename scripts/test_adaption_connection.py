"""Read-only Adaption connection test. Never prints the API key; makes no paid call.

Usage: python scripts/test_adaption_connection.py
Writes reports/adaption_connection.json. Exit 0 on success, 1 on failure, 2 if no key.
"""
from __future__ import annotations

from _common import ROOT, setup_logging, show

from threadmind.adaption_client import connection_test
from threadmind.adaption_workflow import write_json


def main() -> int:
    setup_logging()
    result = connection_test()
    data = result.to_dict()
    write_json(ROOT / "reports" / "adaption_connection.json", data)
    show("connection test", data)
    if not data["key"]["key_present"]:
        return 2
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
