"""Сборка приложения для Windows из корня репозитория."""

from pathlib import Path

from PyInstaller.__main__ import run

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    run(
        [
            "--name=VAK_Filter",
            "--windowed",
            "--onefile",
            "--copy-metadata=vak-journals-filter",
            "--hidden-import=openpyxl",
            f"--paths={root / 'src'}",
            str(root / "main.py"),
        ]
    )
