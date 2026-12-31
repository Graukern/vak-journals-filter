"""Фильтр журналов ВАК."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("vak-journals-filter")
except PackageNotFoundError:
    # Запуск main.py из исходников без установки пакета.
    import tomllib
    from pathlib import Path

    with (Path(__file__).resolve().parents[2] / "pyproject.toml").open("rb") as project:
        __version__ = tomllib.load(project)["project"]["version"]
