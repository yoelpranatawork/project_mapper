# tests/test_app.py

import io
import os
import tempfile
import unittest
from unittest.mock import patch

import yaml

import app
from config.config_manager import SETTING_FILENAME
from config.log_manager import get_logger


def close_logger_handlers():
    logger = get_logger()
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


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
        self.assertFalse(args.tree_only)

    def test_parse_arguments_all_flags(self):
        with patch(
            "sys.argv",
            ["app.py", "-d", "my_dir", "-o", "out.txt", "-c", "cfg.yaml", "-l", "-t"],
        ):
            args = app.parse_arguments()

        self.assertEqual(args.dir, "my_dir")
        self.assertEqual(args.output, "out.txt")
        self.assertEqual(args.config, "cfg.yaml")
        self.assertTrue(args.log)
        self.assertTrue(args.tree_only)

    def test_parse_arguments_tree_only_long_flag(self):
        with patch("sys.argv", ["app.py", "--tree-only"]):
            args = app.parse_arguments()

        self.assertTrue(args.tree_only)

    def test_parse_arguments_unknown_flag_exits(self):
        with patch("sys.argv", ["app.py", "--unknown-flag"]):
            with patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit) as context:
                    app.parse_arguments()

        self.assertNotEqual(context.exception.code, 0)

    def test_parse_arguments_version_flag_shows_metadata(self):
        with patch("sys.argv", ["app.py", "-v"]):
            with patch("sys.stdout", new=io.StringIO()) as fake_stdout:
                with self.assertRaises(SystemExit) as context:
                    app.parse_arguments()

        self.assertEqual(context.exception.code, 0)
        output = fake_stdout.getvalue()
        self.assertIn(f"{app.APPLICATION_NAME} {app.VERSION}", output)
        self.assertIn(f"Author: {app.AUTHOR}", output)
        self.assertIn(app.COPYRIGHT, output)
        self.assertIn(f"License: {app.LICENSE_NAME}", output)

    # ------------------------------------------------------------
    # End-to-end main() & Ctrl+C handling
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
                            "max_input_size_kb": 500,
                            "max_output_size_kb": 2048,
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

    def test_main_tree_only_omits_file_contents(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                project_dir = os.path.join(temp_dir, "sample_project")
                sub_dir = os.path.join(project_dir, "sub")
                os.makedirs(sub_dir)

                with open(os.path.join(sub_dir, "hello.py"), "w", encoding="utf-8") as file:
                    file.write("secret_code = 42\n")

                custom_config = os.path.join(temp_dir, "custom_setting.yaml")
                with open(custom_config, "w", encoding="utf-8") as file:
                    yaml.safe_dump(
                        {
                            "result_filename": "tree.txt",
                            "log_filename": "test.log",
                            "log_level": "INFO",
                            "show_log": False,
                            "max_input_size_kb": 500,
                            "max_output_size_kb": 2048,
                        },
                        file,
                    )

                with patch(
                    "sys.argv",
                    ["app.py", "-d", project_dir, "-c", custom_config, "--tree-only"],
                ):
                    with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                        app.main()

                output_path = os.path.join(project_dir, "tree.txt")
                self.assertTrue(os.path.isfile(output_path))

                with open(output_path, "r", encoding="utf-8") as file:
                    content = file.read()

                self.assertIn("sample_project", content)
                self.assertIn("hello.py", content)
                self.assertNotIn("=" * 50, content)
                self.assertNotIn("secret_code = 42", content)
            finally:
                close_logger_handlers()

    def test_main_uses_per_project_config_and_writes_log_in_working_dir(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                project_dir = os.path.join(temp_dir, "sample_project")
                os.makedirs(project_dir)

                with open(os.path.join(project_dir, "main.py"), "w", encoding="utf-8") as file:
                    file.write("print('ok')\n")

                with open(os.path.join(project_dir, "secret.txt"), "w", encoding="utf-8") as file:
                    file.write("top secret\n")

                # Per-project config inside project_dir.
                project_cfg = os.path.join(project_dir, SETTING_FILENAME)
                with open(project_cfg, "w", encoding="utf-8") as file:
                    yaml.safe_dump(
                        {
                            "result_filename": "proj_out.txt",
                            "log_filename": "proj.log",
                            "show_log": True,
                            "exclude": {"files": ["secret.txt"]},
                        },
                        file,
                    )

                with patch("sys.argv", ["app.py", "-d", project_dir]):
                    with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                        app.main()

                close_logger_handlers()

                output_path = os.path.join(project_dir, "proj_out.txt")
                log_path = os.path.join(project_dir, "proj.log")

                self.assertTrue(os.path.isfile(output_path))
                self.assertTrue(os.path.isfile(log_path))

                with open(output_path, "r", encoding="utf-8") as file:
                    output_content = file.read()

                tree_part = output_content.split("=" * 50, 1)[0]
                self.assertIn("main.py", output_content)
                self.assertIn("print('ok')", output_content)
                self.assertIn("project_mapper_setting.yaml", tree_part)
                self.assertNotIn("secret.txt", tree_part)
                self.assertNotIn("# secret.txt", output_content)
                self.assertNotIn("top secret", output_content)
                self.assertNotIn("proj.log", tree_part)
                self.assertNotIn("# proj.log", output_content)
                self.assertNotIn("proj_out.txt", tree_part)
                self.assertNotIn("# proj_out.txt", output_content)
            finally:
                close_logger_handlers()

    def test_main_keyboard_interrupt_during_scan_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                custom_config = os.path.join(temp_dir, "custom_setting.yaml")
                with open(custom_config, "w", encoding="utf-8") as file:
                    yaml.safe_dump({"show_log": False, "log_level": "INFO"}, file)

                with patch("sys.argv", ["app.py", "-d", temp_dir, "-c", custom_config]):
                    with patch("app.read_dir_structure", side_effect=KeyboardInterrupt):
                        with patch("config.log_manager.sys.stdout", new=io.StringIO()) as fake_stdout:
                            with self.assertRaises(SystemExit) as context:
                                app.main()

                self.assertEqual(context.exception.code, 130)
                self.assertIn("cancelled by user", fake_stdout.getvalue().lower())
            finally:
                close_logger_handlers()

    def test_main_keyboard_interrupt_before_logger_setup_exits_cleanly(self):
        with patch("app.run", side_effect=KeyboardInterrupt):
            with patch("sys.stdout", new=io.StringIO()) as fake_stdout:
                with self.assertRaises(SystemExit) as context:
                    app.main()

        self.assertEqual(context.exception.code, 130)
        self.assertIn("cancelled by user", fake_stdout.getvalue().lower())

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
