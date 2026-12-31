#!/usr/bin/env python

"""
Основной модуль запуска приложения для анализа журналов ВАК.
"""

import tkinter as tk

from . import __version__
from .gui import JournalAnalyzerApp


def main():
    """
    Функция запуска приложения
    """
    root = tk.Tk()
    root.title(f"Фильтр журналов ВАК 2.3.4 — v{__version__}")
    root.geometry("800x400")
    root.minsize(700, 350)

    JournalAnalyzerApp(root)
    root.mainloop()
