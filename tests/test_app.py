# tests/test_app.py

import io
import logging
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import yaml

import app
from config.log_manager import get_logger


def close_logger_handlers():
    logger = get_logger()
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


def create_silent_logger(level=logging.DEBUG):
    logger = logging.getLogger("test_project_mapper")
    logger.handlers.clear()
    logger.setLevel(level)
    logger.addHandler(logging.NullHandler())
    return logger


class TestApp(unittest.TestCase):
    def tearDown(self):
        close_logger_handlers()

    # ------------------------------------------------------------
    # CLI argument parsing
    # ------------------------------------------------------------

    def test_parse_arguments_defaults(self):
        with patch("sys.argv", ["app.py"]):
            args = app.parse_arguments()

        self.assertIsNone(args.dir)
        self.assertIsNone(args.output)
        self.assertIsNone(args.config)
        self.assertFalse(args.log)

    def test_parse_arguments_all_flags(self):
        with patch(
            "sys.argv",
            ["app.py", "-d", "my_dir", "-o", "out.txt", "-c", "cfg.yaml", "-l"],
        ):
            args = app.parse_arguments()

        self.assertEqual(args.dir, "my_dir")
        self.assertEqual(args.output, "out.txt")
        self.assertEqual(args.config, "cfg.yaml")
        self.assertTrue(args.log)

    def test_parse_arguments_unknown_flag_exits(self):
        with patch("sys.argv", ["app.py", "--unknown-flag"]):
            with patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit) as context:
                    app.parse_arguments()

        self.assertNotEqual(context.exception.code, 0)

    def test_parse_arguments_version_flag(self):
        with patch("sys.argv", ["app.py", "-v"]):
            with patch("sys.stdout", new=io.StringIO()) as fake_stdout:
                with self.assertRaises(SystemExit) as context:
                    app.parse_arguments()

        self.assertEqual(context.exception.code, 0)
        self.assertIn(f"{app.APPLICATION_NAME} {app.VERSION}", fake_stdout.getvalue())

    # ------------------------------------------------------------
    # Exclusions & traversal
    # ------------------------------------------------------------

    def test_is_excluded_skips_symlink_and_logs(self):
        logger = MagicMock()
        dir_item = MagicMock()
        dir_item.is_symlink.return_value = True
        dir_item.path = "/fake/link"

        result = app.is_excluded(set(), set(), set(), dir_item, logger)

        self.assertTrue(result)
        logger.info.assert_called_once()

    def test_read_dir_structure_sorts_dirs_before_files_and_applies_exclusions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            os.makedirs(os.path.join(temp_dir, "zeta_dir"))
            os.makedirs(os.path.join(temp_dir, "Alpha_dir"))
            os.makedirs(os.path.join(temp_dir, ".GIT"))  # case-insensitive exclude

            for rel_path in [
                "b_file.txt",
                "a_file.txt",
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
                    "folders": [".git"],
                    "files": [],
                    # Includes empty/whitespace/"*"/"." entries to verify clean ignoring.
                    "extensions": [".pyc", "log", "*.tmp", "", "   ", "*", "."],
                },
            }

            logger = create_silent_logger()
            data = app.read_dir_structure_iterative(setting, temp_dir, logger)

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
            data = app.read_dir_structure_iterative(setting, temp_dir, logger)
            names = [os.path.basename(path) for _, path in data]

            self.assertIn("real.txt", names)
            self.assertNotIn("link.txt", names)

    # ------------------------------------------------------------
    # Tree formatting & file reading
    # ------------------------------------------------------------

    def test_format_dir_to_tree_string_empty_returns_empty(self):
        logger = create_silent_logger()
        self.assertEqual(app.format_dir_to_tree_string([], logger), "")

    def test_format_dir_to_tree_string_builds_expected_tree(self):
        root = os.path.join("C:", "project") if os.name == "nt" else "/project"
        structure = [
            ("dir", root),
            ("dir", os.path.join(root, "src")),
            ("file", os.path.join(root, "src", "main.py")),
            ("file", os.path.join(root, "app.py")),
        ]
        logger = create_silent_logger()

        tree = app.format_dir_to_tree_string(structure, logger)

        expected = (
            "project\n"
            "├── src\n"
            "│   └── main.py\n"
            "└── app.py\n"
        )
        self.assertEqual(tree, expected)

    def test_append_file_contents_handles_missing_newline_and_non_utf8(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            text_path = os.path.join(temp_dir, "no_newline.py")
            bin_path = os.path.join(temp_dir, "binary.dat")

            with open(text_path, "w", encoding="utf-8") as file:
                file.write("print('hi')")  # no trailing newline

            with open(bin_path, "wb") as file:
                file.write(b"\xff\xfe\x00\x80")

            structure = [
                ("dir", temp_dir),
                ("file", text_path),
                ("file", bin_path),
            ]
            logger = create_silent_logger()
            tree_str = app.format_dir_to_tree_string(structure, logger)

            result = app.append_file_contents_to_tree_string(structure, tree_str, temp_dir, logger)

            self.assertIn("=" * 50, result)
            self.assertIn("# no_newline.py\nprint('hi')\n\n", result)
            self.assertIn("# binary.dat\n[Cannot read file as UTF-8]\n\n", result)

    def test_write_dir_structure_tree_to_file_handles_os_error(self):
        logger = MagicMock()
        setting = {"result_filename": "result.txt"}

        with patch("builtins.open", side_effect=PermissionError("Denied")):
            result = app.write_dir_structure_tree_to_file(setting, "/fake", "tree", logger)

        self.assertIsNone(result)
        logger.error.assert_called_once()

    # ------------------------------------------------------------
    # End-to-end main()
    # ------------------------------------------------------------

    def test_main_end_to_end_maps_target_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                project_dir = os.path.join(temp_dir, "sample_project")
                sub_dir = os.path.join(project_dir, "sub")
                os.makedirs(sub_dir)

                with open(os.path.join(sub_dir, "hello.py"), "w", encoding="utf-8") as file:
                    file.write("x = 1\n")

                with open(os.path.join(project_dir, "ignored.pyc"), "w", encoding="utf-8") as file:
                    file.write("compiled")

                custom_config = os.path.join(temp_dir, "custom_setting.yaml")
                with open(custom_config, "w", encoding="utf-8") as file:
                    yaml.safe_dump(
                        {
                            "result_filename": "default.txt",
                            "log_filename": "test.log",
                            "log_level": "INFO",
                            "show_log": False,
                            "exclude": {"extensions": [".pyc"]},
                        },
                        file,
                    )

                with patch(
                    "sys.argv",
                    ["app.py", "-d", project_dir, "-c", custom_config, "-o", "mapped.txt"],
                ):
                    with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                        app.main()

                output_path = os.path.join(project_dir, "mapped.txt")
                self.assertTrue(os.path.isfile(output_path))

                with open(output_path, "r", encoding="utf-8") as file:
                    content = file.read()

                self.assertIn("sample_project", content)
                self.assertIn("hello.py", content)
                self.assertIn("x = 1", content)
                self.assertNotIn("ignored.pyc", content)
            finally:
                close_logger_handlers()

    def test_main_nonexistent_target_dir_exits_with_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                missing_dir = os.path.join(temp_dir, "does_not_exist")
                custom_config = os.path.join(temp_dir, "custom_setting.yaml")
                with open(custom_config, "w", encoding="utf-8") as file:
                    yaml.safe_dump({"show_log": False, "log_level": "INFO"}, file)

                with patch("sys.argv", ["app.py", "-d", missing_dir, "-c", custom_config]):
                    with patch("config.log_manager.sys.stdout", new=io.StringIO()) as fake_stdout:
                        with self.assertRaises(SystemExit) as context:
                            app.main()

                self.assertEqual(context.exception.code, 1)
                self.assertIn("[ERROR]", fake_stdout.getvalue())
            finally:
                close_logger_handlers()


if __name__ == "__main__":
    unittest.main()
