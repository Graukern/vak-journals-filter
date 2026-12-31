"""Расположение локальной базы приложения."""

import sys
from pathlib import Path

DEFAULT_DATABASE = "vak_journals_2.3.4.json"


def database_path(filename=DEFAULT_DATABASE):
    if getattr(sys, "frozen", False):
        directory = Path(sys.executable).parent
    else:
        project = Path(__file__).resolve().parents[2]
        directory = project if (project / "pyproject.toml").is_file() else Path.cwd()
    return directory / filename
