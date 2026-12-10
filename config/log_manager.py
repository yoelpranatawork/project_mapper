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


def _attach_file_handler(logger, log_file_path, log_level, formatter):
    # Create and attach a FileHandler; raises OSError if the path is not writable.
    file_handler = logging.FileHandler(log_file_path, mode="a", encoding="utf-8")
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)


def setup_logging(setting, log_dir, fallback_dir=None):
    # Configure application logging based on the loaded settings.
    #
    # - Console logging is always enabled (for both dev and .exe) when stdout exists.
    # - File logging is enabled only when show_log is True, targeting log_dir
    #   and falling back to fallback_dir if log_dir is read-only/inaccessible.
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
        primary_log_path = os.path.join(log_dir, log_filename)

        try:
            _attach_file_handler(logger, primary_log_path, log_level, formatter)

        except OSError as primary_error:
            has_distinct_fallback = (
                fallback_dir is not None
                and os.path.abspath(fallback_dir) != os.path.abspath(log_dir)
            )

            if has_distinct_fallback:
                fallback_log_path = os.path.join(fallback_dir, log_filename)

                try:
                    _attach_file_handler(logger, fallback_log_path, log_level, formatter)
                    logger.warning(
                        "Cannot write log file to %s (read-only or inaccessible): %s. "
                        "Falling back to %s.",
                        primary_log_path,
                        primary_error,
                        fallback_log_path,
                    )

                except OSError as fallback_error:
                    logger.warning(
                        "Cannot write log file to %s (%s) or fallback %s (%s). "
                        "Continuing with console logging only.",
                        primary_log_path,
                        primary_error,
                        fallback_log_path,
                        fallback_error,
                    )
            else:
                logger.warning(
                    "Cannot write log file to %s (read-only or inaccessible): %s. "
                    "Continuing with console logging only.",
                    primary_log_path,
                    primary_error,
                )

    return logger


def emit_startup_logs(logger, startup_logs):
    # Emit buffered (level, message) entries collected before logging was initialized.
    for level_name, message in startup_logs:
        level = _resolve_log_level(level_name)
        logger.log(level, message)
