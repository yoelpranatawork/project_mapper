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
# result_filename : Name of the generated output file (saved in the target dir).
# log_filename    : Name of the log file (saved in the application/exe dir).
# log_level       : Minimum log level -> DEBUG, INFO, WARNING, ERROR, CRITICAL.
# show_log        : true  -> Write logs to both console and log_filename.
#                   false -> Write logs to console only (no log file created).
#
# exclude         : Items to skip when scanning the target directory.
#                   Each section (folders, files, extensions) is optional.
#                   Remove a section if you do not want to exclude that category.
#
# Example:
#   result_filename: my_project_map.txt
#   log_filename: project_mapper.log
#   log_level: INFO
#   show_log: false
#   exclude:
#     folders:
#       - .git
#       - node_modules
#     files:
#       - .env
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
            "THIRD_PARTY_NOTICES.txt",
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


def validate_setting(yaml_dict):
    # If the setting file could not be loaded, use all defaults.
    if yaml_dict is None:
        return copy.deepcopy(DEFAULT_SETTING), False

    setting = copy.deepcopy(yaml_dict)

    # This tells read_setting() whether the setting file
    # needs to be rewritten.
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


def read_setting(application_dir, custom_config_path=None):
    # Collect startup log messages as (level, message) tuples so they
    # can be emitted right after log_manager initializes.
    startup_logs = []

    is_custom_config = custom_config_path is not None

    if is_custom_config:
        setting_file_path = os.path.abspath(custom_config_path)
    else:
        setting_file_path = os.path.join(application_dir, SETTING_FILENAME)

    startup_logs.append(("INFO", f"Loading setting file: {setting_file_path}"))

    yaml_dict, load_error = load_setting_file(setting_file_path)

    # Handle missing or unreadable setting files.
    if yaml_dict is None:
        setting = copy.deepcopy(DEFAULT_SETTING)

        if load_error:
            startup_logs.append(("WARNING", load_error))

        if is_custom_config:
            startup_logs.append(("WARNING", "Using default settings because custom config could not be loaded."))
            return setting, startup_logs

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

        return setting, startup_logs

    # Validate and repair the loaded settings.
    setting, setting_changed = validate_setting(yaml_dict)

    if setting_changed:
        try:
            write_setting_file(setting_file_path, setting, include_header=False)
            startup_logs.append(("WARNING", "Setting had missing/invalid fields and was repaired."))

        except OSError as error:
            startup_logs.append(
                (
                    "WARNING",
                    f"Setting was repaired in memory, but could not rewrite {setting_file_path}: {error}",
                )
            )
    else:
        startup_logs.append(("INFO", "Done loading setting file."))

    return setting, startup_logs
