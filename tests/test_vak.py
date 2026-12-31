import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from vak_filter.sources.vak import TITLES, discover, download


class DocumentsTests(unittest.IsolatedAsyncioTestCase):
    async def test_selects_two_documents_ignoring_unrelated_content(self):
        session = MagicMock()
        session.get.return_value.__aenter__.return_value = MagicMock()
        items = [{"name": "Письмо", "info": "Обычный текст"}]
        urls = []
        for i, title in enumerate(TITLES):
            url = f"https://vak.gisnauka.ru/s3-files/{i}.pdf"
            urls.append(url)
            link = {"type": "a", "attributes": {"href": url}, "children": [title]}
            items.append({"name": title, "info": json.dumps([{"children": [link]}])})
        session.get.return_value.__aenter__.return_value.json = AsyncMock(
            return_value={"results": items}
        )
        self.assertEqual(await discover(session), tuple(urls))

    async def test_invalid_pdf_not_cached(self):
        session = MagicMock()
        session.get.return_value.__aenter__.return_value = MagicMock()
        response = session.get.return_value.__aenter__.return_value
        response.status = 200

        async def chunks(size):
            yield b"not a PDF"

        response.content.iter_chunked = chunks
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                await download(
                    session, "https://vak.gisnauka.ru/s3-files/1.pdf", Path(tmp)
                )
            self.assertFalse(list(Path(tmp).iterdir()))

    async def test_cache_integrity(self):
        session = MagicMock()
        session.get.return_value.__aenter__.return_value = MagicMock()
        response = session.get.return_value.__aenter__.return_value
        response.status = 200

        async def chunks(size):
            yield b"%PDF-1.6\n%%EOF"

        response.content.iter_chunked = chunks
        with tempfile.TemporaryDirectory() as tmp:
            url = "https://vak.gisnauka.ru/s3-files/1.pdf"
            path = await download(session, url, Path(tmp))
            self.assertEqual(await download(session, url, Path(tmp)), path)
            session.get.assert_called_once()
            path.write_bytes(b"corrupt")
            await download(session, url, Path(tmp))
            self.assertEqual(session.get.call_count, 2)
