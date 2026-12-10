# app.py

import argparse
import os
import sys

from config.config_manager import read_setting
from config.log_manager import emit_startup_logs, get_logger, setup_logging
from core import (
    append_file_contents_to_tree_string,
    format_dir_to_tree_string,
    read_dir_structure,
    write_dir_structure_tree_to_file,
)


# Application metadata.
APPLICATION_NAME = "Project Mapper"
VERSION = "1.1.0"
AUTHOR = "Yoel Pranata <yoelpranata.work@gmail.com>"
COPYRIGHT = "Copyright (c) 2026 Yoel Pranata"
LICENSE_NAME = "PROJECT MAPPER CUSTOM FREE DISTRIBUTION LICENSE"


def parse_arguments():
    # Parse command-line arguments.
    # RawTextHelpFormatter preserves newlines in --version and --help output.
    parser = argparse.ArgumentParser(
        prog=APPLICATION_NAME.lower().replace(" ", "_"),
        description="Map a project directory tree and file contents into a single text file.",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"{APPLICATION_NAME} {VERSION}\nAuthor: {AUTHOR}\n{COPYRIGHT}\nLicense: {LICENSE_NAME}",
    )
    parser.add_argument(
        "-d",
        "--dir",
        default=None,
        help="Target project directory to map (defaults to current working directory).",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Override the output result filename or path for this run.",
    )
    parser.add_argument(
        "-c",
        "--config",
        default=None,
        help="Path to a custom configuration YAML file.",
    )
    parser.add_argument(
        "-l",
        "--log",
        action="store_true",
        help="Enable writing logs to the log file for this run.",
    )
    parser.add_argument(
        "-t",
        "--tree-only",
        action="store_true",
        help="Output only the directory tree without file contents.",
    )

    return parser.parse_args()


def run():
    args = parse_arguments()

    # Locate the directory where the application (.exe or script) resides.
    if getattr(sys, "frozen", False):
        application_dir = os.path.dirname(sys.executable)
    else:
        application_dir = os.path.dirname(os.path.abspath(__file__))

    # Determine the target directory to map.
    working_dir = os.path.abspath(args.dir) if args.dir else os.getcwd()

    # Load settings (custom -> working_dir -> application_dir), apply CLI overrides,
    # and initialize logging in the resolved log directory (with fallback to application_dir).
    setting, log_dir, startup_logs = read_setting(
        application_dir,
        working_dir=working_dir,
        custom_config_path=args.config,
    )

    if args.output:
        setting["result_filename"] = args.output

    if args.log:
        setting["show_log"] = True

    logger = setup_logging(setting, log_dir, fallback_dir=application_dir)
    emit_startup_logs(logger, startup_logs)

    logger.info("Starting %s %s", APPLICATION_NAME, VERSION)
    logger.info("Program directory: %s", application_dir)
    logger.info("Target directory: %s", working_dir)

    if not os.path.isdir(working_dir):
        logger.error("Target directory does not exist or is not a directory: %s", working_dir)
        sys.exit(1)

    logger.info("Reading directory structure...")
    dir_structure_data = read_dir_structure(setting, working_dir, logger)

    dir_count = sum(1 for item_type, _ in dir_structure_data if item_type == "dir")
    file_count = sum(1 for item_type, _ in dir_structure_data if item_type == "file")
    logger.info("Done reading directory structure (%d folder(s), %d file(s)).", dir_count, file_count)

    logger.info("Formatting directory tree...")
    output_str = format_dir_to_tree_string(dir_structure_data, logger)
    logger.info("Done formatting directory tree.")

    if args.tree_only:
        logger.info("Tree-only mode enabled; skipping file contents.")
    else:
        logger.info("Reading file contents...")
        output_str = append_file_contents_to_tree_string(
            setting,
            dir_structure_data,
            output_str,
            working_dir,
            logger,
        )
        logger.info("Done reading file contents.")

    logger.debug("Directory tree result:\n%s", output_str)

    result_file_path = write_dir_structure_tree_to_file(setting, working_dir, output_str, logger)

    if result_file_path is None:
        sys.exit(1)

    output_size_kb = len(output_str.encode("utf-8")) / 1024
    logger.info(
        "Success! Mapped %d folder(s) and %d file(s) (%.1f KB). Result was saved to: %s",
        dir_count,
        file_count,
        output_size_kb,
        result_file_path,
    )


def main():
    try:
        run()
    except KeyboardInterrupt:
        active_logger = get_logger()
        if active_logger.handlers:
            active_logger.warning("Operation cancelled by user (Ctrl+C).")
        elif sys.stdout is not None:
            print("\nOperation cancelled by user (Ctrl+C).")
        sys.exit(130)


if __name__ == "__main__":
    main()
