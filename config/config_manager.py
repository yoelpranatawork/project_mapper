# config/config_manager.py

import copy
import os

import yaml


SETTING_FILENAME = "project_mapper_setting.yaml"

VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

# Header comment written when generating a new default configuration file.
SETTING_HEADER_COMMENT = """\
# ==============================================================================
# Project Mapper Configuration (project_mapper_setting.yaml)
# ==============================================================================
#
# result_filename    : Name of the generated output file (in the target dir).
# log_filename       : Name of the log file (next to the active config file).
# log_level          : Minimum log level -> DEBUG, INFO, WARNING, ERROR, CRITICAL.
# show_log           : true  -> Write logs to both console and log_filename.
#                      false -> Write logs to console only (no log file created).
# max_input_size_kb  : Maximum single file size to read in KB (0 = no limit).
# max_output_size_kb : Maximum total output file size in KB (0 = no limit).
#
# Per-project config : Place a project_mapper_setting.yaml inside any project
#                      folder to override the global config for that project.
#                      Missing keys inherit defaults automatically.
#
# exclude            : Items to skip when scanning the target directory.
#                      Folders and files support wildcards (*, ?), e.g.:
#                        - *.min.js
#                        - .env.*
#                        - temp_*
#                      Each section (folders, files, extensions) is optional.
#
# Example:
#   result_filename: my_project_map.txt
#   log_filename: project_mapper.log
#   log_level: INFO
#   show_log: true
#   max_input_size_kb: 500
#   max_output_size_kb: 2048
#   exclude:
#     folders:
#       - .git
#       - node_modules
#       - temp_*
#     files:
#       - .env
#       - .env.*
#       - *.min.js
#     extensions:
#       - .pyc
#       - png        # Leading "." or "*." is optional (e.g. ".png", "png", "*.png")
# ==============================================================================

"""

# These are the settings used when project_mapper_setting.yaml does not exist
# or cannot be loaded correctly.
DEFAULT_SETTING = {
    "result_filename": "result.txt",
    "log_filename": "project_mapper.log",
    "log_level": "INFO",
    "show_log": True,
    "max_input_size_kb": 500,
    "max_output_size_kb": 2048,
    "exclude": {
        "folders": [
            ".venv",
            "venv",
            ".git",
            "dist",
            "build",
            "target",
            "secrets",
            "__pycache__",
            ".pytest_cache",
            ".mypy_cache",
            ".ruff_cache",
            "node_modules",
            ".idea",
            ".vscode",
        ],
        "files": [
            ".gitignore",
            "README.md",
            "LICENSE",
            ".env",
            ".env.local",
            ".env.production",
            ".env.development",
            ".env.test",
            ".DS_Store",
            "Thumbs.db",
            "package-lock.json",
            "yarn.lock",
            "pnpm-lock.yaml",
            "poetry.lock",
            "id_rsa",
            "id_ed25519",
        ],
        "extensions": [
            ".pyc",
            ".log",
            ".pem",
            ".key",
            ".exe",
            ".dll",
            ".so",
            ".dylib",
            ".bin",
            ".zip",
            ".tar",
            ".gz",
            ".7z",
            ".rar",
            ".db",
            ".sqlite",
            ".sqlite3",
            ".map",
            ".png",
            ".jpg",
            ".jpeg",
            ".gif",
            ".ico",
            ".webp",
            ".pdf",
            ".woff",
            ".woff2",
            ".ttf",
        ],
    },
}


def load_setting_file(setting_file_path):
    # Read and parse the setting file.
    #
    # Returns a tuple: (yaml_dict, error_message)
    #
    # yaml_dict is None when the file cannot be loaded correctly.
    # Validation and repair are handled separately by validate_setting().

    try:
        with open(setting_file_path, encoding="utf-8") as stream:
            yaml_dict = yaml.safe_load(stream)

        # safe_load() returns None when the YAML file is empty.
        # Treat an empty setting file as an empty dictionary so
        # validate_setting() repairs missing optional fields.
        if yaml_dict is None:
            yaml_dict = {}

        # The top-level YAML structure must be a dictionary.
        if not isinstance(yaml_dict, dict):
            raise ValueError("Setting file must contain a dictionary.")

        return yaml_dict, None

    except FileNotFoundError:
        return None, f"Setting file not found: {setting_file_path}"

    except yaml.YAMLError as error:
        return None, f"Invalid YAML syntax in setting file {setting_file_path}: {error}"

    except (OSError, ValueError) as error:
        return None, f"Cannot load setting file {setting_file_path}: {error}"


def _validate_size_limit_kb(setting, key, validation_warnings):
    # Validate max_input_size_kb / max_output_size_kb.
    # - 0 means no limit.
    # - Negative integers are converted to positive values with a warning.
    # - Missing or non-integer values fall back to DEFAULT_SETTING[key].
    default_value = DEFAULT_SETTING[key]

    if key not in setting:
        setting[key] = default_value
        return True

    raw_value = setting[key]

    # Note: isinstance(True, int) is True in Python, so reject bool explicitly.
    if isinstance(raw_value, bool) or not isinstance(raw_value, int):
        setting[key] = default_value
        validation_warnings.append(
            f"Invalid value for {key} ({raw_value!r}); using default ({default_value} KB)."
        )
        return True

    if raw_value < 0:
        repaired_value = abs(raw_value)
        setting[key] = repaired_value
        validation_warnings.append(
            f"Negative value for {key} ({raw_value}) was converted to {repaired_value} KB."
        )
        return True

    return False


def validate_setting(yaml_dict, validation_warnings=None):
    # Validate and repair a loaded YAML dictionary.
    # If validation_warnings (a list) is provided, specific repair warnings
    # are appended to it.
    if yaml_dict is None:
        return copy.deepcopy(DEFAULT_SETTING), False

    if validation_warnings is None:
        validation_warnings = []

    setting = copy.deepcopy(yaml_dict)
    setting_changed = False

    # ------------------------------------------------------------
    # show_log
    # ------------------------------------------------------------

    if "show_log" not in setting or not isinstance(setting["show_log"], bool):
        setting["show_log"] = DEFAULT_SETTING["show_log"]
        setting_changed = True

    # ------------------------------------------------------------
    # result_filename
    # ------------------------------------------------------------

    if (
        "result_filename" not in setting
        or not isinstance(setting["result_filename"], str)
        or not setting["result_filename"].strip()
    ):
        setting["result_filename"] = DEFAULT_SETTING["result_filename"]
        setting_changed = True

    # ------------------------------------------------------------
    # log_filename
    # ------------------------------------------------------------

    if (
        "log_filename" not in setting
        or not isinstance(setting["log_filename"], str)
        or not setting["log_filename"].strip()
    ):
        setting["log_filename"] = DEFAULT_SETTING["log_filename"]
        setting_changed = True

    # ------------------------------------------------------------
    # log_level
    # ------------------------------------------------------------

    raw_log_level = setting.get("log_level")

    if isinstance(raw_log_level, str) and raw_log_level.strip().upper() in VALID_LOG_LEVELS:
        setting["log_level"] = raw_log_level.strip().upper()
    else:
        setting["log_level"] = DEFAULT_SETTING["log_level"]
        setting_changed = True

    # ------------------------------------------------------------
    # max_input_size_kb & max_output_size_kb
    # ------------------------------------------------------------

    if _validate_size_limit_kb(setting, "max_input_size_kb", validation_warnings):
        setting_changed = True

    if _validate_size_limit_kb(setting, "max_output_size_kb", validation_warnings):
        setting_changed = True

    # ------------------------------------------------------------
    # exclude
    # ------------------------------------------------------------

    # The exclude section belongs to the user.
    # Each exclude member is validated independently, and missing
    # members are intentionally left missing.
    if "exclude" in setting:
        if not isinstance(setting["exclude"], dict):
            setting["exclude"] = {}
            setting_changed = True
        else:
            exclude = setting["exclude"]

            if "folders" in exclude and not isinstance(exclude["folders"], list):
                exclude["folders"] = copy.deepcopy(DEFAULT_SETTING["exclude"]["folders"])
                setting_changed = True

            if "files" in exclude and not isinstance(exclude["files"], list):
                exclude["files"] = copy.deepcopy(DEFAULT_SETTING["exclude"]["files"])
                setting_changed = True

            if "extensions" in exclude and not isinstance(exclude["extensions"], list):
                exclude["extensions"] = copy.deepcopy(DEFAULT_SETTING["exclude"]["extensions"])
                setting_changed = True

    return setting, setting_changed


def write_setting_file(setting_file_path, setting, include_header=False):
    # Write the setting dictionary to the YAML file.
    #
    # Any PermissionError or OSError is handled by read_setting()
    # so read-only directories do not crash the application.
    with open(setting_file_path, "w", encoding="utf-8") as file:
        if include_header:
            file.write(SETTING_HEADER_COMMENT)

        yaml.safe_dump(setting, file, sort_keys=False)


def read_setting(application_dir, working_dir=None, custom_config_path=None):
    # Resolve and load configuration with priority:
    #   1. Explicit custom config path (-c / --config)
    #   2. Per-project config in working_dir (if it exists)
    #   3. Global config in application_dir
    #
    # Returns: (setting, log_dir, startup_logs)
    startup_logs = []

    abs_app_dir = os.path.abspath(application_dir)
    abs_working_dir = os.path.abspath(working_dir) if working_dir else abs_app_dir

    project_config_path = os.path.join(abs_working_dir, SETTING_FILENAME)
    global_config_path = os.path.join(abs_app_dir, SETTING_FILENAME)

    if custom_config_path is not None:
        config_mode = "custom"
        setting_file_path = os.path.abspath(custom_config_path)
        log_dir = os.path.dirname(setting_file_path) or abs_app_dir

    elif abs_working_dir != abs_app_dir and os.path.isfile(project_config_path):
        config_mode = "project"
        setting_file_path = project_config_path
        log_dir = abs_working_dir

    else:
        config_mode = "global"
        setting_file_path = global_config_path
        log_dir = abs_app_dir

    startup_logs.append(("INFO", f"Loading {config_mode} setting file: {setting_file_path}"))

    yaml_dict, load_error = load_setting_file(setting_file_path)

    # ------------------------------------------------------------
    # Case 1: Setting file could not be loaded
    # ------------------------------------------------------------
    if yaml_dict is None:
        setting = copy.deepcopy(DEFAULT_SETTING)

        if load_error:
            startup_logs.append(("WARNING", load_error))

        if config_mode == "custom":
            if not os.path.isdir(log_dir):
                log_dir = abs_app_dir
            startup_logs.append(
                ("WARNING", "Using default settings because custom config could not be loaded.")
            )
            return setting, log_dir, startup_logs

        if config_mode == "project":
            startup_logs.append(
                (
                    "WARNING",
                    "Per-project setting file could not be loaded; using default settings in memory "
                    "without modifying the project file.",
                )
            )
            return setting, log_dir, startup_logs

        # Global config missing/unreadable: create a fresh default file in application_dir.
        try:
            write_setting_file(setting_file_path, setting, include_header=True)
            startup_logs.append(("INFO", "Default setting file was created."))

        except OSError as error:
            startup_logs.append(
                (
                    "WARNING",
                    f"Cannot write default setting file to {setting_file_path} (read-only or inaccessible): {error}. "
                    "Continuing with default settings in memory.",
                )
            )

        return setting, log_dir, startup_logs

    # ------------------------------------------------------------
    # Case 2: Validate loaded settings
    # ------------------------------------------------------------
    validation_warnings = []
    setting, setting_changed = validate_setting(yaml_dict, validation_warnings)

    for warning_msg in validation_warnings:
        startup_logs.append(("WARNING", warning_msg))

    if setting_changed:
        if config_mode in ("custom", "project"):
            # Do not overwrite per-project or custom configs; inherit defaults in memory.
            startup_logs.append(
                (
                    "WARNING",
                    f"{config_mode.capitalize()} setting file is missing or has invalid field(s); "
                    "inheriting defaults in memory without modifying the file.",
                )
            )
        else:
            try:
                write_setting_file(setting_file_path, setting, include_header=False)
                startup_logs.append(("WARNING", "Global setting had missing/invalid fields and was repaired."))

            except OSError as error:
                startup_logs.append(
                    (
                        "WARNING",
                        f"Setting was repaired in memory, but could not rewrite {setting_file_path}: {error}",
                    )
                )
    else:
        startup_logs.append(("INFO", "Done loading setting file."))

    return setting, log_dir, startup_logs
