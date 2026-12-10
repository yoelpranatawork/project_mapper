# core.py

import fnmatch
import os


BINARY_CHECK_CHUNK_SIZE = 4096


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
    # It remains as a placeholder for a future implementation (v2.0.0).
    return None


def _matches_any_pattern(name, patterns):
    # Fast exact-match lookup first, then wildcard pattern matching (*, ?, []).
    if name in patterns:
        return True

    return any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)


def is_excluded(excluded_folders, excluded_files, excluded_extensions, dir_item, logger):
    # Check whether the current item should be skipped.
    # Symlinks are skipped to avoid loops and unintended external reads.
    try:
        if dir_item.is_symlink():
            logger.info("Skipping symlink: %s", dir_item.path)
            return True

        item_name = dir_item.name.lower()

        if dir_item.is_dir(follow_symlinks=False) and _matches_any_pattern(item_name, excluded_folders):
            return True

        if dir_item.is_file(follow_symlinks=False):
            if _matches_any_pattern(item_name, excluded_files):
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


def is_binary_file(file_path, chunk_size=BINARY_CHECK_CHUNK_SIZE):
    # Inspect the first chunk in binary mode; null bytes indicate a binary file.
    with open(file_path, "rb") as file:
        chunk = file.read(chunk_size)

    return b"\x00" in chunk


def _build_single_file_block(item_path, relative_path, max_input_size_kb, max_input_bytes, logger):
    # Build the formatted text block for a single file, respecting size limits,
    # binary detection, UTF-8 decoding, and filesystem error handling.
    header = f"# {relative_path}\n"

    try:
        file_size_bytes = os.path.getsize(item_path)

        if max_input_bytes is not None and file_size_bytes > max_input_bytes:
            file_size_kb = file_size_bytes / 1024
            logger.warning(
                "Skipping %s: file size (%.1f KB) exceeds max input limit (%d KB).",
                relative_path,
                file_size_kb,
                max_input_size_kb,
            )
            return f"{header}[Skipped: file size ({file_size_kb:.1f} KB) exceeds limit ({max_input_size_kb} KB)]\n\n"

        if is_binary_file(item_path):
            logger.warning("Skipping binary file: %s", relative_path)
            return f"{header}[Skipped: binary file]\n\n"

        with open(item_path, "r", encoding="utf-8") as file:
            file_content = file.read()

        logger.debug("Done reading file: %s", relative_path)

        if file_content.endswith("\n"):
            return f"{header}{file_content}\n"

        return f"{header}{file_content}\n\n"

    except UnicodeDecodeError:
        logger.warning("Cannot read file as UTF-8: %s", relative_path)
        return f"{header}[Cannot read file as UTF-8]\n\n"

    except PermissionError:
        logger.warning("Cannot access file: %s", relative_path)
        return f"{header}[Cannot access file]\n\n"

    except OSError as error:
        logger.warning("Cannot read file %s: %s", relative_path, error)
        return f"{header}[Cannot access file]\n\n"


def append_file_contents_to_tree_string(setting, dir_structure_data, dir_tree_str, root_dir, logger):
    chunks = [
        dir_tree_str,
        "\n",
        "=" * 50,
        "\n",
    ]

    max_input_size_kb = setting.get("max_input_size_kb", 0)
    max_input_bytes = max_input_size_kb * 1024 if max_input_size_kb > 0 else None

    max_output_size_kb = setting.get("max_output_size_kb", 0)
    max_output_bytes = max_output_size_kb * 1024 if max_output_size_kb > 0 else None

    current_bytes = sum(len(part.encode("utf-8")) for part in chunks)

    file_entries = [
        item_path
        for item_type, item_path in dir_structure_data
        if item_type == "file"
    ]

    for index, item_path in enumerate(file_entries):
        relative_path = os.path.relpath(item_path, root_dir)
        logger.debug("Reading file: %s", relative_path)

        file_block = _build_single_file_block(
            item_path=item_path,
            relative_path=relative_path,
            max_input_size_kb=max_input_size_kb,
            max_input_bytes=max_input_bytes,
            logger=logger,
        )

        if max_output_bytes is not None:
            block_bytes = len(file_block.encode("utf-8"))

            if current_bytes + block_bytes > max_output_bytes:
                remaining_count = len(file_entries) - index
                notice = (
                    f"[Output stopped: reached max output size limit ({max_output_size_kb} KB). "
                    f"Remaining {remaining_count} file(s) omitted.]\n"
                )
                chunks.append(notice)
                logger.warning(
                    "Output stopped: reached max output size limit (%d KB). %d remaining file(s) omitted.",
                    max_output_size_kb,
                    remaining_count,
                )
                break

            current_bytes += block_bytes

        chunks.append(file_block)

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
