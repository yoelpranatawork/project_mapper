# tests/test_core.py

import logging
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import core


def create_silent_logger(level=logging.DEBUG):
    logger = logging.getLogger("test_project_mapper_core")
    logger.handlers.clear()
    logger.setLevel(level)
    logger.addHandler(logging.NullHandler())
    return logger


class TestCore(unittest.TestCase):
    # ------------------------------------------------------------
    # Exclusions & traversal
    # ------------------------------------------------------------

    def test_is_excluded_skips_symlink_and_logs(self):
        logger = MagicMock()
        dir_item = MagicMock()
        dir_item.is_symlink.return_value = True
        dir_item.path = "/fake/link"

        result = core.is_excluded(set(), set(), set(), dir_item, logger)

        self.assertTrue(result)
        logger.info.assert_called_once()

    def test_is_excluded_supports_wildcard_patterns_for_folders_and_files(self):
        logger = create_silent_logger()

        folder_item = MagicMock()
        folder_item.is_symlink.return_value = False
        folder_item.is_dir.return_value = True
        folder_item.is_file.return_value = False
        folder_item.name = "Temp_Build"

        self.assertTrue(core.is_excluded({"temp_*"}, set(), set(), folder_item, logger))

        file_item = MagicMock()
        file_item.is_symlink.return_value = False
        file_item.is_dir.return_value = False
        file_item.is_file.return_value = True
        file_item.name = "bundle.min.js"

        self.assertTrue(core.is_excluded(set(), {"*.min.js"}, set(), file_item, logger))

        env_item = MagicMock()
        env_item.is_symlink.return_value = False
        env_item.is_dir.return_value = False
        env_item.is_file.return_value = True
        env_item.name = ".env.staging"

        self.assertTrue(core.is_excluded(set(), {".env.*"}, set(), env_item, logger))

    def test_read_dir_structure_sorts_dirs_before_files_and_applies_wildcards(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            os.makedirs(os.path.join(temp_dir, "zeta_dir"))
            os.makedirs(os.path.join(temp_dir, "Alpha_dir"))
            os.makedirs(os.path.join(temp_dir, ".GIT"))
            os.makedirs(os.path.join(temp_dir, "temp_cache"))

            for rel_path in [
                "b_file.txt",
                "a_file.txt",
                "app.min.js",
                ".env.staging",
                "skip.pyc",
                "skip.log",
                "skip.tmp",
                "custom_result.txt",
                "custom_app.log",
                "no_extension",
                os.path.join("Alpha_dir", "inner.py"),
            ]:
                with open(os.path.join(temp_dir, rel_path), "w", encoding="utf-8") as file:
                    file.write("sample")

            setting = {
                "result_filename": "custom_result.txt",
                "log_filename": "custom_app.log",
                "exclude": {
                    "folders": [".git", "temp_*"],
                    "files": ["*.min.js", ".env.*"],
                    "extensions": [".pyc", "log", "*.tmp", "", "   ", "*", "."],
                },
            }

            logger = create_silent_logger()
            data = core.read_dir_structure_iterative(setting, temp_dir, logger)

            rel_entries = [
                (item_type, os.path.relpath(path, temp_dir) if path != temp_dir else ".")
                for item_type, path in data
            ]

            self.assertEqual(
                rel_entries,
                [
                    ("dir", "."),
                    ("dir", "Alpha_dir"),
                    ("file", os.path.join("Alpha_dir", "inner.py")),
                    ("dir", "zeta_dir"),
                    ("file", "a_file.txt"),
                    ("file", "b_file.txt"),
                    ("file", "no_extension"),
                ],
            )

    def test_read_dir_structure_skips_real_symlink_if_supported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target_file = os.path.join(temp_dir, "real.txt")
            link_file = os.path.join(temp_dir, "link.txt")

            with open(target_file, "w", encoding="utf-8") as file:
                file.write("hello")

            try:
                os.symlink(target_file, link_file)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation requires elevated privileges on this OS.")

            setting = {"result_filename": "result.txt", "log_filename": "app.log", "exclude": {}}
            logger = create_silent_logger()
            data = core.read_dir_structure_iterative(setting, temp_dir, logger)
            names = [os.path.basename(path) for _, path in data]

            self.assertIn("real.txt", names)
            self.assertNotIn("link.txt", names)

    # ------------------------------------------------------------
    # Tree formatting
    # ------------------------------------------------------------

    def test_format_dir_to_tree_string_empty_returns_empty(self):
        logger = create_silent_logger()
        self.assertEqual(core.format_dir_to_tree_string([], logger), "")

    def test_format_dir_to_tree_string_builds_expected_tree(self):
        root = os.path.join("C:", "project") if os.name == "nt" else "/project"
        structure = [
            ("dir", root),
            ("dir", os.path.join(root, "src")),
            ("file", os.path.join(root, "src", "main.py")),
            ("file", os.path.join(root, "app.py")),
        ]
        logger = create_silent_logger()

        tree = core.format_dir_to_tree_string(structure, logger)

        expected = (
            "project\n"
            "├── src\n"
            "│   └── main.py\n"
            "└── app.py\n"
        )
        self.assertEqual(tree, expected)

    # ------------------------------------------------------------
    # Binary detection, file reading & size limits
    # ------------------------------------------------------------

    def test_is_binary_file_detects_null_bytes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            text_path = os.path.join(temp_dir, "plain.txt")
            bin_path = os.path.join(temp_dir, "data.bin")

            with open(text_path, "w", encoding="utf-8") as file:
                file.write("hello world\n")

            with open(bin_path, "wb") as file:
                file.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")

            self.assertFalse(core.is_binary_file(text_path))
            self.assertTrue(core.is_binary_file(bin_path))

    def test_append_file_contents_handles_binary_and_non_utf8_and_missing_newline(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            text_path = os.path.join(temp_dir, "no_newline.py")
            binary_path = os.path.join(temp_dir, "binary.dat")
            non_utf8_path = os.path.join(temp_dir, "bad_utf8.txt")

            with open(text_path, "w", encoding="utf-8") as file:
                file.write("print('hi')")

            with open(binary_path, "wb") as file:
                file.write(b"\x00\x01\x02\x03")

            with open(non_utf8_path, "wb") as file:
                file.write(b"\xff\xfe\xfd")  # invalid UTF-8 without null byte

            structure = [
                ("dir", temp_dir),
                ("file", text_path),
                ("file", binary_path),
                ("file", non_utf8_path),
            ]
            setting = {"max_input_size_kb": 0, "max_output_size_kb": 0}
            logger = create_silent_logger()
            tree_str = core.format_dir_to_tree_string(structure, logger)

            result = core.append_file_contents_to_tree_string(
                setting, structure, tree_str, temp_dir, logger
            )

            self.assertIn("=" * 50, result)
            self.assertIn("# no_newline.py\nprint('hi')\n\n", result)
            self.assertIn("# binary.dat\n[Skipped: binary file]\n\n", result)
            self.assertIn("# bad_utf8.txt\n[Cannot read file as UTF-8]\n\n", result)

    def test_append_file_contents_respects_max_input_size_kb(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            small_path = os.path.join(temp_dir, "small.txt")
            large_path = os.path.join(temp_dir, "large.txt")

            with open(small_path, "w", encoding="utf-8") as file:
                file.write("small ok")

            with open(large_path, "w", encoding="utf-8") as file:
                file.write("X" * 2048)  # 2.0 KB

            structure = [
                ("dir", temp_dir),
                ("file", small_path),
                ("file", large_path),
            ]
            setting = {"max_input_size_kb": 1, "max_output_size_kb": 0}
            logger = create_silent_logger()
            tree_str = core.format_dir_to_tree_string(structure, logger)

            result = core.append_file_contents_to_tree_string(
                setting, structure, tree_str, temp_dir, logger
            )

            # Large file still appears in tree, but content is skipped.
            self.assertIn("└── large.txt", tree_str)
            self.assertIn("# small.txt\nsmall ok\n\n", result)
            self.assertIn("# large.txt\n[Skipped: file size (2.0 KB) exceeds limit (1 KB)]\n\n", result)
            self.assertNotIn("X" * 2048, result)

    def test_append_file_contents_respects_max_output_size_kb(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            first_path = os.path.join(temp_dir, "a_first.txt")
            second_path = os.path.join(temp_dir, "b_second.txt")
            third_path = os.path.join(temp_dir, "c_third.txt")

            with open(first_path, "w", encoding="utf-8") as file:
                file.write("A" * 600)

            with open(second_path, "w", encoding="utf-8") as file:
                file.write("B" * 600)

            with open(third_path, "w", encoding="utf-8") as file:
                file.write("C" * 600)

            structure = [
                ("dir", temp_dir),
                ("file", first_path),
                ("file", second_path),
                ("file", third_path),
            ]
            # 1 KB = 1024 bytes: tree + first file (~740 bytes) fits, second pushes over 1024.
            setting = {"max_input_size_kb": 0, "max_output_size_kb": 1}
            logger = create_silent_logger()
            tree_str = core.format_dir_to_tree_string(structure, logger)

            result = core.append_file_contents_to_tree_string(
                setting, structure, tree_str, temp_dir, logger
            )

            # Full tree is preserved.
            self.assertIn("a_first.txt", result)
            self.assertIn("b_second.txt", result)
            self.assertIn("c_third.txt", result)

            # Only first file's content fits; remaining 2 omitted with clear notice.
            self.assertIn("A" * 600, result)
            self.assertNotIn("B" * 600, result)
            self.assertNotIn("C" * 600, result)
            self.assertIn(
                "[Output stopped: reached max output size limit (1 KB). Remaining 2 file(s) omitted.]",
                result,
            )

    def test_write_dir_structure_tree_to_file_handles_os_error(self):
        logger = MagicMock()
        setting = {"result_filename": "result.txt"}

        with patch("builtins.open", side_effect=PermissionError("Denied")):
            result = core.write_dir_structure_tree_to_file(setting, "/fake", "tree", logger)

        self.assertIsNone(result)
        logger.error.assert_called_once()


if __name__ == "__main__":
    unittest.main()
