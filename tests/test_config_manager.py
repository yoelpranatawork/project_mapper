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
        # Mutating returned dict must not affect DEFAULT_SETTING.
        setting["exclude"]["folders"].append("custom_folder")
        self.assertNotIn("custom_folder", DEFAULT_SETTING["exclude"]["folders"])

    def test_validate_setting_valid_config_not_changed(self):
        user_config = {
            "show_log": False,
            "result_filename": "custom.txt",
            "log_filename": "custom.log",
            "log_level": "debug",
            "exclude": {
                "folders": [".git"],
            },
        }

        setting, changed = validate_setting(user_config)

        self.assertFalse(changed)
        self.assertFalse(setting["show_log"])
        self.assertEqual(setting["result_filename"], "custom.txt")
        self.assertEqual(setting["log_filename"], "custom.log")
        self.assertEqual(setting["log_level"], "DEBUG")
        self.assertEqual(setting["exclude"], {"folders": [".git"]})
        self.assertNotIn("files", setting["exclude"])
        self.assertNotIn("extensions", setting["exclude"])

    def test_validate_setting_repairs_only_invalid_fields(self):
        broken_config = {
            "show_log": "yes",
            "result_filename": "   ",
            "log_filename": 123,
            "log_level": "TRACE",
            "exclude": {
                "folders": "not-a-list",
                "files": [".env"],
            },
        }

        setting, changed = validate_setting(broken_config)

        self.assertTrue(changed)
        self.assertEqual(setting["show_log"], DEFAULT_SETTING["show_log"])
        self.assertEqual(setting["result_filename"], DEFAULT_SETTING["result_filename"])
        self.assertEqual(setting["log_filename"], DEFAULT_SETTING["log_filename"])
        self.assertEqual(setting["log_level"], DEFAULT_SETTING["log_level"])
        self.assertEqual(setting["exclude"]["folders"], DEFAULT_SETTING["exclude"]["folders"])
        self.assertEqual(setting["exclude"]["files"], [".env"])
        self.assertNotIn("extensions", setting["exclude"])

    def test_validate_setting_invalid_exclude_section_becomes_empty_dict(self):
        broken_config = {
            "show_log": True,
            "result_filename": "result.txt",
            "log_filename": "project_mapper.log",
            "log_level": "INFO",
            "exclude": ["invalid"],
        }

        setting, changed = validate_setting(broken_config)

        self.assertTrue(changed)
        self.assertEqual(setting["exclude"], {})

    def test_read_setting_creates_default_file_with_header_when_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            setting, startup_logs = read_setting(temp_dir)
            setting_path = os.path.join(temp_dir, SETTING_FILENAME)

            self.assertEqual(setting, DEFAULT_SETTING)
            self.assertTrue(os.path.isfile(setting_path))

            with open(setting_path, "r", encoding="utf-8") as file:
                content = file.read()

            self.assertTrue(content.startswith(SETTING_HEADER_COMMENT))
            loaded = yaml.safe_load(content)
            self.assertEqual(loaded, DEFAULT_SETTING)

        levels = [level for level, _ in startup_logs]
        self.assertIn("WARNING", levels)
        self.assertIn("INFO", levels)

    def test_read_setting_repairs_existing_file_and_rewrites(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            setting_path = os.path.join(temp_dir, SETTING_FILENAME)
            with open(setting_path, "w", encoding="utf-8") as file:
                yaml.safe_dump({"result_filename": "", "show_log": False}, file)

            setting, startup_logs = read_setting(temp_dir)

            self.assertEqual(setting["result_filename"], DEFAULT_SETTING["result_filename"])
            self.assertFalse(setting["show_log"])

            with open(setting_path, "r", encoding="utf-8") as file:
                rewritten = yaml.safe_load(file)

            self.assertEqual(rewritten["result_filename"], DEFAULT_SETTING["result_filename"])

        self.assertTrue(any(level == "WARNING" and "repaired" in msg.lower() for level, msg in startup_logs))

    def test_read_setting_valid_file_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            setting_path = os.path.join(temp_dir, SETTING_FILENAME)
            original_content = (
                "# Keep my custom comment\n"
                "result_filename: result.txt\n"
                "log_filename: project_mapper.log\n"
                "log_level: INFO\n"
                "show_log: false\n"
            )
            with open(setting_path, "w", encoding="utf-8") as file:
                file.write(original_content)

            setting, startup_logs = read_setting(temp_dir)

            with open(setting_path, "r", encoding="utf-8") as file:
                after_content = file.read()

        self.assertEqual(after_content, original_content)
        self.assertFalse(setting["show_log"])
        self.assertFalse(any(level == "WARNING" for level, _ in startup_logs))

    def test_read_setting_custom_config_missing_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_custom = os.path.join(temp_dir, "custom.yaml")
            setting, startup_logs = read_setting(temp_dir, custom_config_path=missing_custom)

            self.assertEqual(setting, DEFAULT_SETTING)
            self.assertFalse(os.path.exists(missing_custom))

        self.assertTrue(any(level == "WARNING" for level, _ in startup_logs))

    def test_read_setting_readonly_dir_warns_and_uses_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("config.config_manager.write_setting_file", side_effect=PermissionError("Access denied")):
                setting, startup_logs = read_setting(temp_dir)

        self.assertEqual(setting, DEFAULT_SETTING)
        self.assertTrue(
            any(level == "WARNING" and "read-only" in msg.lower() for level, msg in startup_logs)
        )


if __name__ == "__main__":
    unittest.main()
