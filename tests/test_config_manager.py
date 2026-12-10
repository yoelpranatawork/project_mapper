# tests/test_config_manager.py

import os
import tempfile
import unittest
from unittest.mock import patch

import yaml

from config.config_manager import (
    DEFAULT_SETTING,
    SETTING_FILENAME,
    SETTING_HEADER_COMMENT,
    load_setting_file,
    read_setting,
    validate_setting,
)


class TestConfigManager(unittest.TestCase):
    def test_load_setting_file_missing_returns_none_and_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_path = os.path.join(temp_dir, SETTING_FILENAME)
            yaml_dict, error = load_setting_file(missing_path)

        self.assertIsNone(yaml_dict)
        self.assertIsInstance(error, str)
        self.assertIn("not found", error.lower())

    def test_load_setting_file_empty_returns_empty_dict(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = os.path.join(temp_dir, SETTING_FILENAME)
            with open(file_path, "w", encoding="utf-8") as file:
                file.write("")

            yaml_dict, error = load_setting_file(file_path)

        self.assertEqual(yaml_dict, {})
        self.assertIsNone(error)

    def test_load_setting_file_non_dict_returns_none_and_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = os.path.join(temp_dir, SETTING_FILENAME)
            with open(file_path, "w", encoding="utf-8") as file:
                file.write("- item1\n- item2\n")

            yaml_dict, error = load_setting_file(file_path)

        self.assertIsNone(yaml_dict)
        self.assertIsNotNone(error)

    def test_load_setting_file_invalid_yaml_returns_none_and_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = os.path.join(temp_dir, SETTING_FILENAME)
            with open(file_path, "w", encoding="utf-8") as file:
                file.write("show_log: [unclosed\n")

            yaml_dict, error = load_setting_file(file_path)

        self.assertIsNone(yaml_dict)
        self.assertIsNotNone(error)

    def test_validate_setting_none_returns_defaults_copy(self):
        setting, changed = validate_setting(None)

        self.assertEqual(setting, DEFAULT_SETTING)
        self.assertFalse(changed)
        setting["exclude"]["folders"].append("custom_folder")
        self.assertNotIn("custom_folder", DEFAULT_SETTING["exclude"]["folders"])

    def test_validate_setting_valid_config_with_zero_limits_not_changed(self):
        user_config = {
            "show_log": False,
            "result_filename": "custom.txt",
            "log_filename": "custom.log",
            "log_level": "debug",
            "max_input_size_kb": 0,
            "max_output_size_kb": 0,
            "exclude": {
                "folders": [".git"],
            },
        }

        warnings = []
        setting, changed = validate_setting(user_config, warnings)

        self.assertFalse(changed)
        self.assertEqual(warnings, [])
        self.assertFalse(setting["show_log"])
        self.assertEqual(setting["result_filename"], "custom.txt")
        self.assertEqual(setting["log_filename"], "custom.log")
        self.assertEqual(setting["log_level"], "DEBUG")
        self.assertEqual(setting["max_input_size_kb"], 0)
        self.assertEqual(setting["max_output_size_kb"], 0)
        self.assertEqual(setting["exclude"], {"folders": [".git"]})

    def test_validate_setting_repairs_invalid_fields_and_rejects_bool_size(self):
        broken_config = {
            "show_log": "yes",
            "result_filename": "   ",
            "log_filename": 123,
            "log_level": "TRACE",
            "max_input_size_kb": "500",
            "max_output_size_kb": True,
            "exclude": {
                "folders": "not-a-list",
                "files": [".env"],
            },
        }

        warnings = []
        setting, changed = validate_setting(broken_config, warnings)

        self.assertTrue(changed)
        self.assertEqual(setting["show_log"], DEFAULT_SETTING["show_log"])
        self.assertEqual(setting["result_filename"], DEFAULT_SETTING["result_filename"])
        self.assertEqual(setting["log_filename"], DEFAULT_SETTING["log_filename"])
        self.assertEqual(setting["log_level"], DEFAULT_SETTING["log_level"])
        self.assertEqual(setting["max_input_size_kb"], DEFAULT_SETTING["max_input_size_kb"])
        self.assertEqual(setting["max_output_size_kb"], DEFAULT_SETTING["max_output_size_kb"])
        self.assertEqual(setting["exclude"]["folders"], DEFAULT_SETTING["exclude"]["folders"])
        self.assertEqual(setting["exclude"]["files"], [".env"])
        self.assertNotIn("extensions", setting["exclude"])
        self.assertTrue(any("max_input_size_kb" in msg for msg in warnings))
        self.assertTrue(any("max_output_size_kb" in msg for msg in warnings))

    def test_validate_setting_converts_negative_size_limits_with_warning(self):
        config = {
            "show_log": True,
            "result_filename": "result.txt",
            "log_filename": "project_mapper.log",
            "log_level": "INFO",
            "max_input_size_kb": -250,
            "max_output_size_kb": -1024,
        }

        warnings = []
        setting, changed = validate_setting(config, warnings)

        self.assertTrue(changed)
        self.assertEqual(setting["max_input_size_kb"], 250)
        self.assertEqual(setting["max_output_size_kb"], 1024)
        self.assertTrue(any("max_input_size_kb" in msg and "250" in msg for msg in warnings))
        self.assertTrue(any("max_output_size_kb" in msg and "1024" in msg for msg in warnings))

    def test_validate_setting_invalid_exclude_section_becomes_empty_dict(self):
        broken_config = {
            "show_log": True,
            "result_filename": "result.txt",
            "log_filename": "project_mapper.log",
            "log_level": "INFO",
            "max_input_size_kb": 500,
            "max_output_size_kb": 2048,
            "exclude": ["invalid"],
        }

        setting, changed = validate_setting(broken_config)

        self.assertTrue(changed)
        self.assertEqual(setting["exclude"], {})

    def test_read_setting_creates_default_file_with_header_when_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            setting, log_dir, startup_logs = read_setting(temp_dir)
            setting_path = os.path.join(temp_dir, SETTING_FILENAME)

            self.assertEqual(setting, DEFAULT_SETTING)
            self.assertEqual(log_dir, os.path.abspath(temp_dir))
            self.assertTrue(os.path.isfile(setting_path))

            with open(setting_path, "r", encoding="utf-8") as file:
                content = file.read()

            self.assertTrue(content.startswith(SETTING_HEADER_COMMENT))
            loaded = yaml.safe_load(content)
            self.assertEqual(loaded, DEFAULT_SETTING)

        levels = [level for level, _ in startup_logs]
        self.assertIn("WARNING", levels)
        self.assertIn("INFO", levels)

    def test_read_setting_repairs_existing_global_file_and_rewrites(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            setting_path = os.path.join(temp_dir, SETTING_FILENAME)
            with open(setting_path, "w", encoding="utf-8") as file:
                yaml.safe_dump({"result_filename": "", "show_log": False}, file)

            setting, log_dir, startup_logs = read_setting(temp_dir)

            self.assertEqual(log_dir, os.path.abspath(temp_dir))
            self.assertEqual(setting["result_filename"], DEFAULT_SETTING["result_filename"])
            self.assertEqual(setting["max_input_size_kb"], DEFAULT_SETTING["max_input_size_kb"])
            self.assertFalse(setting["show_log"])

            with open(setting_path, "r", encoding="utf-8") as file:
                rewritten = yaml.safe_load(file)

            self.assertEqual(rewritten["result_filename"], DEFAULT_SETTING["result_filename"])

        self.assertTrue(any(level == "WARNING" and "repaired" in msg.lower() for level, msg in startup_logs))

    def test_read_setting_valid_global_file_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            setting_path = os.path.join(temp_dir, SETTING_FILENAME)
            original_content = (
                "# Keep my custom comment\n"
                "result_filename: result.txt\n"
                "log_filename: project_mapper.log\n"
                "log_level: INFO\n"
                "show_log: false\n"
                "max_input_size_kb: 500\n"
                "max_output_size_kb: 2048\n"
            )
            with open(setting_path, "w", encoding="utf-8") as file:
                file.write(original_content)

            setting, log_dir, startup_logs = read_setting(temp_dir)

            with open(setting_path, "r", encoding="utf-8") as file:
                after_content = file.read()

        self.assertEqual(after_content, original_content)
        self.assertEqual(log_dir, os.path.abspath(temp_dir))
        self.assertFalse(setting["show_log"])
        self.assertFalse(any(level == "WARNING" for level, _ in startup_logs))

    def test_read_setting_uses_per_project_config_without_rewriting(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app_dir = os.path.join(temp_dir, "app_dir")
            working_dir = os.path.join(temp_dir, "project_dir")
            os.makedirs(app_dir)
            os.makedirs(working_dir)

            # Minimal per-project config omitting global keys.
            project_config_path = os.path.join(working_dir, SETTING_FILENAME)
            original_project_yaml = "exclude:\n  folders:\n    - custom_cache\n"
            with open(project_config_path, "w", encoding="utf-8") as file:
                file.write(original_project_yaml)

            setting, log_dir, startup_logs = read_setting(app_dir, working_dir=working_dir)

            with open(project_config_path, "r", encoding="utf-8") as file:
                after_project_yaml = file.read()

            # Per-project file must NOT be rewritten, and global file must NOT be created.
            self.assertEqual(after_project_yaml, original_project_yaml)
            self.assertFalse(os.path.exists(os.path.join(app_dir, SETTING_FILENAME)))

        self.assertEqual(log_dir, os.path.abspath(working_dir))
        self.assertEqual(setting["exclude"], {"folders": ["custom_cache"]})
        self.assertEqual(setting["result_filename"], DEFAULT_SETTING["result_filename"])
        self.assertEqual(setting["max_input_size_kb"], DEFAULT_SETTING["max_input_size_kb"])
        self.assertTrue(any(level == "WARNING" and "inheriting defaults" in msg.lower() for level, msg in startup_logs))

    def test_read_setting_falls_back_to_app_dir_when_project_config_absent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app_dir = os.path.join(temp_dir, "app_dir")
            working_dir = os.path.join(temp_dir, "project_dir")
            os.makedirs(app_dir)
            os.makedirs(working_dir)

            global_config_path = os.path.join(app_dir, SETTING_FILENAME)
            with open(global_config_path, "w", encoding="utf-8") as file:
                yaml.safe_dump(
                    {
                        "result_filename": "global_out.txt",
                        "log_filename": "project_mapper.log",
                        "log_level": "INFO",
                        "show_log": False,
                        "max_input_size_kb": 100,
                        "max_output_size_kb": 1000,
                    },
                    file,
                )

            setting, log_dir, startup_logs = read_setting(app_dir, working_dir=working_dir)

            self.assertEqual(log_dir, os.path.abspath(app_dir))
            self.assertEqual(setting["result_filename"], "global_out.txt")
            self.assertFalse(os.path.exists(os.path.join(working_dir, SETTING_FILENAME)))
            self.assertFalse(any(level == "WARNING" for level, _ in startup_logs))

    def test_read_setting_custom_config_sets_log_dir_and_does_not_rewrite(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app_dir = os.path.join(temp_dir, "app_dir")
            custom_dir = os.path.join(temp_dir, "custom_dir")
            os.makedirs(app_dir)
            os.makedirs(custom_dir)

            custom_path = os.path.join(custom_dir, "my_config.yaml")
            original_yaml = "max_input_size_kb: -100\n"
            with open(custom_path, "w", encoding="utf-8") as file:
                file.write(original_yaml)

            setting, log_dir, startup_logs = read_setting(app_dir, custom_config_path=custom_path)

            with open(custom_path, "r", encoding="utf-8") as file:
                after_yaml = file.read()

        self.assertEqual(after_yaml, original_yaml)
        self.assertEqual(log_dir, os.path.abspath(custom_dir))
        self.assertEqual(setting["max_input_size_kb"], 100)
        self.assertTrue(any(level == "WARNING" and "100" in msg for level, msg in startup_logs))

    def test_read_setting_custom_config_missing_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_custom = os.path.join(temp_dir, "missing_dir", "custom.yaml")
            setting, log_dir, startup_logs = read_setting(temp_dir, custom_config_path=missing_custom)

            self.assertEqual(setting, DEFAULT_SETTING)
            self.assertEqual(log_dir, os.path.abspath(temp_dir))
            self.assertFalse(os.path.exists(missing_custom))

        self.assertTrue(any(level == "WARNING" for level, _ in startup_logs))

    def test_read_setting_readonly_dir_warns_and_uses_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("config.config_manager.write_setting_file", side_effect=PermissionError("Access denied")):
                setting, log_dir, startup_logs = read_setting(temp_dir)

        self.assertEqual(setting, DEFAULT_SETTING)
        self.assertEqual(log_dir, os.path.abspath(temp_dir))
        self.assertTrue(
            any(level == "WARNING" and "read-only" in msg.lower() for level, msg in startup_logs)
        )


if __name__ == "__main__":
    unittest.main()
