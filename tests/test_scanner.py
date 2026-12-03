"""Unit tests for the recursive filesystem scanner."""

from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from scanner import scan_directory, validate_directory


class TestScanner(unittest.TestCase):
    """Test cases for directory validation and recursive scanning."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_invalid_empty_path(self) -> None:
        with self.assertRaises(ValueError):
            validate_directory("")
        with self.assertRaises(ValueError):
            validate_directory("   ")

    def test_nonexistent_folder_path(self) -> None:
        missing = self.root / "does_not_exist"
        with self.assertRaises(FileNotFoundError):
            validate_directory(missing)

    def test_file_path_instead_of_folder(self) -> None:
        file_path = self.root / "sample.txt"
        file_path.write_text("hello", encoding="utf-8")
        with self.assertRaises(NotADirectoryError):
            validate_directory(file_path)

    def test_nested_folders_recursive_scan(self) -> None:
        sub1 = self.root / "alpha"
        sub2 = sub1 / "beta" / "gamma"
        sub2.mkdir(parents=True)

        f1 = self.root / "root.txt"
        f2 = sub1 / "nested1.bin"
        f3 = sub2 / "deep.log"

        f1.write_bytes(b"12345")
        f2.write_bytes(b"abcdefghij")
        f3.write_bytes(b"xyz")

        result = scan_directory(self.root)

        self.assertFalse(result.cancelled)
        self.assertEqual(result.total_files, 3)
        self.assertEqual(result.total_size, 5 + 10 + 3)
        discovered_names = {f.name for f in result.files}
        self.assertEqual(discovered_names, {"root.txt", "nested1.bin", "deep.log"})

    def test_empty_directory_scan(self) -> None:
        result = scan_directory(self.root)
        self.assertEqual(result.total_files, 0)
        self.assertEqual(result.total_size, 0)
        self.assertEqual(result.files, [])

    def test_scan_cancellation(self) -> None:
        for i in range(10):
            (self.root / f"file_{i}.txt").write_bytes(b"data")

        cancel_event = threading.Event()
        cancel_event.set()
        result = scan_directory(self.root, cancel_event=cancel_event)

        self.assertTrue(result.cancelled)
        self.assertEqual(result.total_files, 0)

    def test_permission_error_handled_gracefully(self) -> None:
        (self.root / "good.txt").write_bytes(b"ok")
        sub = self.root / "restricted"
        sub.mkdir()

        original_scandir = __import__("os").scandir

        def guarded_scandir(path):
            if Path(path) == sub:
                raise PermissionError("Access denied")
            return original_scandir(path)

        with patch("scanner.os.scandir", side_effect=guarded_scandir):
            result = scan_directory(self.root)

        self.assertEqual(result.total_files, 1)
        self.assertEqual(result.files[0].name, "good.txt")
        self.assertEqual(len(result.skipped_files), 1)
        self.assertIn("Access denied", result.skipped_files[0][1])


if __name__ == "__main__":
    unittest.main()
