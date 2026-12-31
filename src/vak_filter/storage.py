import json
import os
import tempfile

from .paths import database_path


def save_to_json(data, filename):
    """
    Сохраняет данные в JSON-файл

    Args:
        data: Данные для сохранения
        filename: Имя файла
    """
    full_path = database_path(filename)

    # Замена в пределах одного каталога сохраняет прежнюю базу при сбое записи.
    temp = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=os.path.dirname(full_path), delete=False
    )
    try:
        with temp:
            json.dump(data, temp, ensure_ascii=False, indent=4)
        os.replace(temp.name, full_path)
    finally:
        if os.path.exists(temp.name):
            os.unlink(temp.name)
