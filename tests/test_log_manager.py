# tests/test_log_manager.py

import io
import logging
import os
import tempfile
import unittest
from unittest.mock import patch

from config.log_manager import emit_startup_logs, get_logger, setup_logging


def close_logger_handlers():
    # Close and remove handlers so Windows releases open log files
    # before TemporaryDirectory cleans up.
    logger = get_logger()
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


class TestLogManager(unittest.TestCase):
    def tearDown(self):
        close_logger_handlers()

    def test_setup_logging_show_log_false_creates_no_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                setting = {
                    "show_log": False,
                    "log_filename": "project_mapper.log",
                    "log_level": "INFO",
                }
                with patch("config.log_manager.sys.stdout", new=io.StringIO()) as fake_stdout:
                    logger = setup_logging(setting, temp_dir)
                    logger.info("Console only message")

                log_path = os.path.join(temp_dir, "project_mapper.log")
                self.assertFalse(os.path.exists(log_path))
                self.assertIn("Console only message", fake_stdout.getvalue())
            finally:
                close_logger_handlers()

    def test_setup_logging_show_log_true_writes_and_appends_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                setting = {
                    "show_log": True,
                    "log_filename": "project_mapper.log",
                    "log_level": "INFO",
                }
                with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                    logger = setup_logging(setting, temp_dir)
                    logger.info("First run entry")

                    logger = setup_logging(setting, temp_dir)
                    logger.info("Second run entry")

                close_logger_handlers()

                log_path = os.path.join(temp_dir, "project_mapper.log")
                self.assertTrue(os.path.isfile(log_path))

                with open(log_path, "r", encoding="utf-8") as file:
                    content = file.read()

                self.assertEqual(content.count("First run entry"), 1)
                self.assertEqual(content.count("Second run entry"), 1)
            finally:
                close_logger_handlers()

    def test_setup_logging_respects_log_level(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                info_setting = {
                    "show_log": True,
                    "log_filename": "project_mapper.log",
                    "log_level": "INFO",
                }
                with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                    logger = setup_logging(info_setting, temp_dir)
                    logger.debug("Hidden debug message")
                    logger.info("Visible info message")

                debug_setting = {
                    "show_log": True,
                    "log_filename": "project_mapper.log",
                    "log_level": "DEBUG",
                }
                with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                    logger = setup_logging(debug_setting, temp_dir)
                    logger.debug("Visible debug message")

                close_logger_handlers()

                log_path = os.path.join(temp_dir, "project_mapper.log")
                with open(log_path, "r", encoding="utf-8") as file:
                    content = file.read()

                self.assertNotIn("Hidden debug message", content)
                self.assertIn("Visible info message", content)
                self.assertIn("Visible debug message", content)
            finally:
                close_logger_handlers()

    def test_setup_logging_invalid_level_falls_back_to_info(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                setting = {
                    "show_log": False,
                    "log_filename": "project_mapper.log",
                    "log_level": "NOT_A_VALID_LEVEL",
                }
                with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                    logger = setup_logging(setting, temp_dir)

                self.assertEqual(logger.level, logging.INFO)
            finally:
                close_logger_handlers()

    def test_setup_logging_readonly_dir_warns_and_continues(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                setting = {
                    "show_log": True,
                    "log_filename": "project_mapper.log",
                    "log_level": "INFO",
                }
                with patch("config.log_manager.sys.stdout", new=io.StringIO()) as fake_stdout:
                    with patch(
                        "config.log_manager.logging.FileHandler",
                        side_effect=PermissionError("Access denied"),
                    ):
                        logger = setup_logging(setting, temp_dir)
                        logger.info("Still running")

                output = fake_stdout.getvalue()
                self.assertIn("[WARNING]", output)
                self.assertIn("Cannot write log file", output)
                self.assertIn("Still running", output)
            finally:
                close_logger_handlers()

    def test_setup_logging_handles_none_stdout_safely(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                setting = {
                    "show_log": False,
                    "log_filename": "project_mapper.log",
                    "log_level": "INFO",
                }
                with patch("config.log_manager.sys.stdout", new=None):
                    logger = setup_logging(setting, temp_dir)
                    logger.info("No stdout crash")

                self.assertEqual(logger.handlers, [])
            finally:
                close_logger_handlers()

    def test_emit_startup_logs_writes_expected_levels(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                setting = {
                    "show_log": True,
                    "log_filename": "project_mapper.log",
                    "log_level": "INFO",
                }
                startup_logs = [
                    ("DEBUG", "Startup debug"),
                    ("INFO", "Startup info"),
                    ("WARNING", "Startup warning"),
                    ("ERROR", "Startup error"),
                ]
                with patch("config.log_manager.sys.stdout", new=io.StringIO()):
                    logger = setup_logging(setting, temp_dir)
                    emit_startup_logs(logger, startup_logs)

                close_logger_handlers()

                log_path = os.path.join(temp_dir, "project_mapper.log")
                with open(log_path, "r", encoding="utf-8") as file:
                    content = file.read()

                self.assertNotIn("Startup debug", content)
                self.assertIn("[INFO] Startup info", content)
                self.assertIn("[WARNING] Startup warning", content)
                self.assertIn("[ERROR] Startup error", content)
            finally:
                close_logger_handlers()


if __name__ == "__main__":
    unittest.main()
