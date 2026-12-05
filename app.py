# app.py

import argparse
import os
import sys

from config.config_manager import read_setting
from config.log_manager import emit_startup_logs, setup_logging


# Application name and version.
APPLICATION_NAME = "Project Mapper"
VERSION = "1.0.5"

def parse_arguments():
    # Parse command-line arguments.
    # Unknown flags automatically display usage help and exit.
    parser = argparse.ArgumentParser(
        prog=APPLICATION_NAME.lower().replace(" ", "_"),
        description="Map a project directory tree and file contents into a single text file.",
    )

    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"{APPLICATION_NAME} {VERSION}",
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

    return parser.parse_args()


def sort_dir_contents(dir_entry):
    # Sort using the os.DirEntry object directly to avoid extra stat calls.
    # (False, "abc") comes before (True, "abc"), placing directories before files.
    try:
        is_file = dir_entry.is_file(follow_symlinks=False)
    except OSError:
        is_file = False

    return (is_file, dir_entry.name.lower())


def read_dir_structure_recursive(setting, working_dir, logger):
    # This function is currently not used.
    #
    # It will eventually contain a recursive version of
    # read_dir_structure_iterative().
    #
    # It remains as a placeholder for a future implementation (v2).
    return None


def is_excluded(excluded_folders, excluded_files, excluded_extensions, dir_item, logger):
    # Check whether the current item should be skipped.
    # Symlinks are skipped to avoid loops and unintended external reads.
    try:
        if dir_item.is_symlink():
            logger.info("Skipping symlink: %s", dir_item.path)
            return True

        item_name = dir_item.name.lower()

        if dir_item.is_dir(follow_symlinks=False) and item_name in excluded_folders:
            return True

        if dir_item.is_file(follow_symlinks=False):
            if item_name in excluded_files:
                return True

            file_extension = os.path.splitext(item_name)[1]

            if file_extension in excluded_extensions:
                return True

    except OSError as error:
        logger.warning("Cannot inspect %s: %s", dir_item.path, error)
        return True

    return False


def read_dir_structure_iterative(setting, working_dir, logger):
    return_value = []

    exclude = setting.get("exclude") or {}

    excluded_folders = {
        folder.strip().lower()
        for folder in exclude.get("folders", []) or []
        if isinstance(folder, str) and folder.strip()
    }

    excluded_files = {
        file.strip().lower()
        for file in exclude.get("files", []) or []
        if isinstance(file, str) and file.strip()
    }

    # Always exclude both the configured result file and log file so the
    # mapper never includes its own outputs in the next scan.
    result_filename = setting.get("result_filename")
    if isinstance(result_filename, str) and result_filename.strip():
        excluded_files.add(os.path.basename(result_filename.strip()).lower())

    log_filename = setting.get("log_filename")
    if isinstance(log_filename, str) and log_filename.strip():
        excluded_files.add(os.path.basename(log_filename.strip()).lower())

    # Normalize extensions (e.g. ".py", "py", "*.py" -> ".py").
    # Empty or whitespace-only entries are ignored cleanly.
    excluded_extensions = set()

    for extension in exclude.get("extensions", []) or []:
        if not isinstance(extension, str):
            continue

        extension = extension.strip().lower()

        if extension.startswith("*"):
            extension = extension[1:].strip()

        if not extension or extension == ".":
            continue

        if not extension.startswith("."):
            extension = "." + extension

        excluded_extensions.add(extension)

    # Iterative LIFO stack traversal avoids Python recursion-depth limits.
    stack = [working_dir]

    while stack:
        current_item = stack.pop()

        logger.debug("Checking item: %s", current_item)

        try:
            current_is_file = os.path.isfile(current_item)
        except OSError as error:
            logger.warning("Cannot inspect %s: %s", current_item, error)
            continue

        if current_is_file:
            return_value.append(("file", current_item))
            continue

        try:
            current_is_dir = os.path.isdir(current_item)
        except OSError as error:
            logger.warning("Cannot inspect %s: %s", current_item, error)
            continue

        if current_is_dir:
            return_value.append(("dir", current_item))

            try:
                dir_contents = list(os.scandir(current_item))

                # Push in reverse order so items pop in the desired sorted order.
                dir_contents.sort(key=sort_dir_contents, reverse=True)

            except PermissionError:
                logger.warning("Cannot access directory: %s", current_item)

            except OSError as error:
                logger.warning("Cannot read directory %s: %s", current_item, error)

            else:
                for dir_item in dir_contents:
                    if not is_excluded(excluded_folders, excluded_files, excluded_extensions, dir_item, logger):
                        stack.append(dir_item.path)

    return return_value


def read_dir_structure(setting, working_dir, logger):
    # Read the directory structure and return a list of ("dir"|"file", path).
    return read_dir_structure_iterative(setting, working_dir, logger)


def build_tree_string(children, parent_dir, prefix, tree_lines, root_dir, logger):
    parent_children = children.get(parent_dir, [])

    for index, (item_type, item_path) in enumerate(parent_children):
        is_last = index == len(parent_children) - 1
        connector = "└── " if is_last else "├── "

        base_name = os.path.basename(item_path)
        tree_lines.append(f"{prefix}{connector}{base_name}")

        item_depth = item_path.count(os.sep) - root_dir.count(os.sep)
        logger.debug("%s, depth: %d", base_name, item_depth)

        if item_type == "dir":
            child_prefix = prefix + ("    " if is_last else "│   ")
            build_tree_string(children, item_path, child_prefix, tree_lines, root_dir, logger)


def format_dir_to_tree_string(dir_structure_data, logger):
    if not dir_structure_data:
        return ""

    root_dir = dir_structure_data[0][1]
    children = {}

    for item_type, item_path in dir_structure_data[1:]:
        parent_dir = os.path.dirname(item_path)

        if parent_dir not in children:
            children[parent_dir] = []

        children[parent_dir].append((item_type, item_path))

    logger.debug("Walking through directory data to build tree.")

    root_name = os.path.basename(root_dir) or root_dir
    tree_lines = [root_name]

    build_tree_string(children, root_dir, "", tree_lines, root_dir, logger)

    return "\n".join(tree_lines) + "\n"


def append_file_contents_to_tree_string(dir_structure_data, dir_tree_str, root_dir, logger):
    chunks = [
        dir_tree_str,
        "\n",
        "=" * 50,
        "\n",
    ]

    for item_type, item_path in dir_structure_data:
        if item_type != "file":
            continue

        relative_path = os.path.relpath(item_path, root_dir)
        logger.debug("Reading file: %s", relative_path)

        chunks.append(f"# {relative_path}\n")

        try:
            with open(item_path, "r", encoding="utf-8") as file:
                file_content = file.read()

            chunks.append(file_content)

            if not file_content.endswith("\n"):
                chunks.append("\n")

            chunks.append("\n")
            logger.debug("Done reading file: %s", relative_path)

        except UnicodeDecodeError:
            chunks.append("[Cannot read file as UTF-8]\n\n")
            logger.warning("Cannot read file as UTF-8: %s", relative_path)

        except PermissionError:
            chunks.append("[Cannot access file]\n\n")
            logger.warning("Cannot access file: %s", relative_path)

        except OSError as error:
            chunks.append("[Cannot access file]\n\n")
            logger.warning("Cannot read file %s: %s", relative_path, error)

    return "".join(chunks)


def write_dir_structure_tree_to_file(setting, working_dir, dir_tree_str, logger):
    result_filename = setting["result_filename"]
    result_file_path = os.path.join(working_dir, result_filename)

    try:
        with open(result_file_path, "w", encoding="utf-8") as file:
            file.write(dir_tree_str)

    except OSError as error:
        logger.error("Cannot write result file %s: %s", result_file_path, error)
        return None

    logger.debug("Directory tree was written to: %s", result_file_path)

    return result_file_path


def main():
    args = parse_arguments()

    # Locate the directory where the application (.exe or script) resides.
    if getattr(sys, "frozen", False):
        application_dir = os.path.dirname(sys.executable)
    else:
        application_dir = os.path.dirname(os.path.abspath(__file__))

    # Determine the target directory to map.
    working_dir = os.path.abspath(args.dir) if args.dir else os.getcwd()

    # Load settings first, apply CLI overrides, then initialize logging.
    setting, startup_logs = read_setting(application_dir, custom_config_path=args.config)

    if args.output:
        setting["result_filename"] = args.output

    if args.log:
        setting["show_log"] = True

    logger = setup_logging(setting, application_dir)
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
    dir_tree_str = format_dir_to_tree_string(dir_structure_data, logger)
    logger.info("Done formatting directory tree.")

    logger.info("Reading file contents...")
    dir_tree_str = append_file_contents_to_tree_string(dir_structure_data, dir_tree_str, working_dir, logger)
    logger.info("Done reading file contents.")

    logger.debug("Directory tree result:\n%s", dir_tree_str)

    result_file_path = write_dir_structure_tree_to_file(setting, working_dir, dir_tree_str, logger)

    if result_file_path is None:
        sys.exit(1)

    logger.info("Success! Result was saved to: %s", result_file_path)


if __name__ == "__main__":
    main()
