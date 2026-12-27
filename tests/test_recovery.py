import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from core.recovery import list_backups, load_backup


class RecoveryTests(unittest.TestCase):
    KEY = "20261226-120000-0123abcd"

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / "teal"
        self.folder.mkdir()
        self.data = {
            "id": "teal", "name": "示例", "version": "1.0.0",
            "items": [{"id": "crystal", "name": "晶石"}],
            "blocks": [], "recipes": [],
        }

    def backup(self, key=None, data=None, raw=None):
        path = self.folder / "history" / (key or self.KEY) / "project.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            raw if raw is not None else json.dumps(
                self.data if data is None else data, ensure_ascii=False
            ), encoding="utf-8",
        )
        return path

    def snapshot(self):
        return {
            str(p.relative_to(self.folder)): p.read_bytes() if p.is_file() else None
            for p in self.folder.rglob("*")
        }

    def test_metadata_counts_all_categories(self):
        data = dict(self.data)
        for category in ("blocks", "recipes", "characters", "weapons", "armor", "mobs"):
            data[category] = [{"id": category, "name": "示例"}]
        self.backup(data=data)
        rows = list_backups(self.folder)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(set(row), {"key", "date", "name", "version", "count"})
        self.assertEqual((row["key"], row["name"], row["version"], row["count"]),
                         (self.KEY, "示例", "1.0.0", 7))
        self.assertIsInstance(row["date"], str)
        self.assertTrue(row["date"])

    def test_newest_first_limited_to_forty(self):
        keys = [(datetime(2026, 12, 25) + timedelta(seconds=i)).strftime(
            "%Y%m%d-%H%M%S") + f"-{i:08x}" for i in range(45)]
        for key in reversed(keys):
            self.backup(key)
        self.assertEqual([r["key"] for r in list_backups(self.folder)], keys[::-1][:40])

    def test_ignores_malformed_directory_names(self):
        for key in ("latest", self.KEY + "-extra", "20261226-120000-ABCDEF12"):
            self.backup(key)
        self.assertEqual(list_backups(self.folder), [])

    def test_skips_broken_json(self):
        self.backup()
        self.backup("20261226-130000-abcdef12", raw="{")
        self.assertEqual([r["key"] for r in list_backups(self.folder)], [self.KEY])

    def test_load_round_trip_without_writes(self):
        self.backup()
        before = self.snapshot()
        self.assertEqual(load_backup(self.folder, self.KEY), self.data)
        self.assertEqual(self.snapshot(), before)

    def test_rejects_invalid_keys(self):
        self.backup()
        for key in ("", "..", "../teal", "..\\teal", "/" + self.KEY,
                    str(self.folder / "history" / self.KEY), self.KEY + "\n"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                load_backup(self.folder, key)

    def test_rejects_other_project(self):
        self.backup(data={**self.data, "id": "other"})
        with self.assertRaises(ValueError):
            load_backup(self.folder, self.KEY)
        self.assertEqual(list_backups(self.folder), [])

    def test_invalid_data_raises_without_writes(self):
        for raw in ("{", "null", "[]", "{}"):
            self.backup(raw=raw)
            before = self.snapshot()
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                load_backup(self.folder, self.KEY)
            self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
