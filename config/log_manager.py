# config/log_manager.py

import logging
import os
import sys


LOGGER_NAME = "project_mapper"
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

def get_logger():
    # Return the shared application logger instance.
    return logging.getLogger(LOGGER_NAME)


def _resolve_log_level(level_name):
    # Convert a log level name (e.g. "INFO") into a logging constant.
    # Falls back to logging.INFO if the value is invalid.
    if not isinstance(level_name, str):
        return logging.INFO

    normalized = level_name.strip().upper()
    level = getattr(logging, normalized, None)

    if isinstance(level, int):
        return level

    return logging.INFO


def setup_logging(setting, application_dir):
    # Configure application logging based on the loaded settings.
    #
    # - Console logging is always enabled (for both dev and .exe) when stdout exists.
    # - File logging is enabled only when show_log is True.
    logger = get_logger()
    log_level = _resolve_log_level(setting.get("log_level", "INFO"))

    logger.setLevel(log_level)
    logger.propagate = False

    # Clear existing handlers so repeated setup calls do not duplicate logs.
    if logger.handlers:
        for handler in logger.handlers:
            handler.close()
        logger.handlers.clear()

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    # ------------------------------------------------------------
    # Console handler (always active when stdout is available)
    # ------------------------------------------------------------
    if sys.stdout is not None:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # ------------------------------------------------------------
    # File handler (active only when show_log is True)
    # ------------------------------------------------------------
    if setting.get("show_log", False):
        log_filename = setting.get("log_filename", "project_mapper.log")
        log_file_path = os.path.join(application_dir, log_filename)

        try:
            file_handler = logging.FileHandler(log_file_path, mode="a", encoding="utf-8")
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        except OSError as error:
            # A read-only application directory should not crash the tool.
            logger.warning(
                "Cannot write log file to %s (read-only or inaccessible): %s. Continuing with console logging only.",
                log_file_path,
                error,
            )

    return logger


def emit_startup_logs(logger, startup_logs):
    # Emit buffered (level, message) entries collected before logging was initialized.
    for level_name, message in startup_logs:
        level = _resolve_log_level(level_name)
        logger.log(level, message)
