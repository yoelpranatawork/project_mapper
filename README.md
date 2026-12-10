# Project Mapper

**Project Mapper** is a lightweight tool that helps programmers prepare their projects for AI-assisted programming.

When you're learning or working with AI tools such as ChatGPT, Gemini, or Claude, you may want the AI to understand your existing project before asking questions or requesting changes. However, explaining your directory structure and sharing individual source files manually can be tedious.

Project Mapper simplifies this process by combining your project's directory tree and the contents of its readable files into a single text file. You can then upload the output to a compatible AI chat interface, allowing the AI to understand your project more easily.

## Features

- **Directory tree generation** - Displays your project structure in a readable tree format.
- **File content aggregation (or tree-only mode)** - Combines the directory tree and file contents into one text file, or exports just the directory tree with `-t` / `--tree-only`.
- **Configurable exclusions with wildcards** - Excludes specified folders, files, and file extensions (case-insensitive), with wildcard pattern support (`*`, `?`) for folder and file names.
- **Input & output size limits** - Protects against oversized files (`max_input_size_kb`) and keeps total output within AI context/upload limits (`max_output_size_kb`).
- **Early binary detection** - Detects binary files early before attempting UTF-8 decoding.
- **Per-project & global configuration** - Automatically checks for `project_mapper_setting.yaml` in the target project folder before falling back to the application directory, and repairs invalid global settings cleanly.
- **Console and file logging** - Prints progress, warnings, and errors to the console, with optional appendable logging to `project_mapper.log` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) and automatic fallback if the config directory is read-only.
- **Symlink protection & graceful cancellation** - Skips symbolic links to avoid loops and exits cleanly on `Ctrl+C`.
- **Standalone executable** - Runs on Windows without requiring a separate Python installation.

## Getting Started

### 1. Download and Extract Project Mapper

Download the release archive (for example, `project_mapper-v1.1.0.zip`) from the [Project Mapper v1.1.0 release](https://github.com/yoelpranatawork/project_mapper/releases/tag/v1.1.0) and extract it.

> Note: The v1.1.0 release will be available after it has been published.

The extracted `project_mapper` folder contains:

```text
project_mapper/
├── project_mapper.exe
├── README.md
├── LICENSE
└── THIRD_PARTY_NOTICES.txt
```

### 2. Run Project Mapper

#### Option A: Run from the extracted folder

Open Command Prompt or PowerShell, navigate to the root directory of the project you want to map, and run `project_mapper.exe` using its extracted path:

```powershell
cd "C:\Path\To\Your\Project"
& "C:\Path\To\project_mapper\project_mapper.exe"
```

Project Mapper scans the current working directory and generates `result.txt` by default.

#### Option B: Add to Windows `PATH` (Recommended)

Add the extracted `project_mapper` folder (for example, `C:\Tools\project_mapper`) to your Windows `PATH` environment variable. Once added, you can run `project_mapper` from anywhere in Command Prompt or PowerShell:

```cmd
project_mapper -d "C:\Path\To\Your\Project"
```

Your global `project_mapper_setting.yaml` and `project_mapper.log` files will stay neatly inside that `project_mapper` folder.

> **Windows Command Prompt (`cmd`) tip:** When quoting a directory path, do **not** end it with a trailing backslash (for example, use `"C:\temp"` instead of `"C:\temp\"`), because `cmd` treats `\"` as an escaped quotation mark.

### 3. Share the Result with an AI Chat Tool

After the program finishes, open `result.txt` (or your custom output file).

Upload the file to a compatible AI chat interface, such as ChatGPT, Gemini, or Claude, subject to the service's file-upload capabilities and usage limits.

The AI can then use the directory structure and included file contents as context when helping you understand, troubleshoot, or modify your project.

## Configuration

Project Mapper looks for configuration in the following order:

1. Custom path provided via `-c` / `--config`
2. Per-project config (`project_mapper_setting.yaml` inside the target directory)
3. Global config (`project_mapper_setting.yaml` alongside `project_mapper.exe` or `app.py`)

- If a **per-project** or **custom** config omits keys (such as `log_level` or `max_input_size_kb`), Project Mapper inherits defaults in memory and logs a warning **without modifying** your file.
- If the **global** config does not exist, Project Mapper creates one with header comments and examples. If the application directory is read-only, it logs a warning and continues with default settings in memory.
- When `show_log` is `true`, `log_filename` is written in the **active config's directory** (falling back to the application directory with a warning if that directory is read-only).

The default configuration in v1.1.0 is:

```yaml
result_filename: result.txt
log_filename: project_mapper.log
log_level: INFO
show_log: true
max_input_size_kb: 500
max_output_size_kb: 2048
exclude:
  folders:
    - .venv
    - venv
    - .git
    - dist
    - build
    - target
    - secrets
    - __pycache__
    - .pytest_cache
    - .mypy_cache
    - .ruff_cache
    - node_modules
    - .idea
    - .vscode
  files:
    - .gitignore
    - README.md
    - LICENSE
    - .env
    - .env.local
    - .env.production
    - .env.development
    - .env.test
    - .DS_Store
    - Thumbs.db
    - package-lock.json
    - yarn.lock
    - pnpm-lock.yaml
    - poetry.lock
    - id_rsa
    - id_ed25519
  extensions:
    - .pyc
    - .log
    - .pem
    - .key
    - .exe
    - .dll
    - .so
    - .dylib
    - .bin
    - .zip
    - .tar
    - .gz
    - .7z
    - .rar
    - .db
    - .sqlite
    - .sqlite3
    - .map
    - .png
    - .jpg
    - .jpeg
    - .gif
    - .ico
    - .webp
    - .pdf
    - .woff
    - .woff2
    - .ttf
```

### Configuration Options

| Option | Description |
|---|---|
| `result_filename` | Name of the generated output file (saved in the target directory). Defaults to `result.txt`. |
| `log_filename` | Name of the log file (saved next to the active config file, with fallback to the application directory). Defaults to `project_mapper.log`. |
| `log_level` | Minimum log level: `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. Defaults to `INFO`. |
| `show_log` | `true` writes logs to both the console and `log_filename` (append mode); `false` writes logs to the console only. Defaults to `true`. |
| `max_input_size_kb` | Maximum size in KB for a single input file (`0` = no limit). Oversized files stay in the directory tree with a skipped notice in the content section. Defaults to `500`. |
| `max_output_size_kb` | Maximum total output size in KB (`0` = no limit). The full tree is always kept; file contents stop cleanly with a notice once the limit would be exceeded. Defaults to `2048`. |
| `exclude.folders` | Folder names or wildcard patterns (e.g., `temp_*`, `*.egg-info`) to exclude from scanning. |
| `exclude.files` | File names or wildcard patterns (e.g., `*.min.js`, `.env.*`) to exclude from scanning. |
| `exclude.extensions` | File extensions to exclude (e.g., `.log`, `log`, or `*.log`). |

Folder names, file names, and extensions are matched without regard to letter case.

Both the configured `result_filename` and `log_filename` are automatically excluded from scanning to prevent Project Mapper from including its own output or log files.

### Excluding Sensitive Files

Project Mapper v1.1.0 includes default exclusions for several common sensitive files and folders, including `.env` files, private SSH key filenames, and files ending in `.pem` or `.key`.

You can customize the exclusion lists in `project_mapper_setting.yaml` (including wildcard patterns such as `.env.*` or `*secret*`) to suit your project.

**Always review the generated `result.txt` before sharing it with an AI service.**

The default exclusions are safeguards, not a comprehensive secret scanner. For example:

- Credentials stored in files such as `config.json` will not automatically be excluded unless you add those filenames to the configuration.
- Sensitive files with different names or extensions may still be included.
- Private information embedded in otherwise ordinary source files may appear in the output.

Exclude any files or folders containing passwords, API keys, access tokens, private keys, personal information, or other confidential data before sharing the result.

## Command-Line Options

| Option | Description |
|---|---|
| `-h`, `--help` | Display help information and exit. |
| `-v`, `--version` | Display application name, version, author, copyright, and license, then exit. |
| `-d DIR`, `--dir DIR` | Target project directory to map (defaults to current working directory). |
| `-o OUTPUT`, `--output OUTPUT` | Override the output result filename or path for this run. |
| `-c CONFIG`, `--config CONFIG` | Path to a custom configuration YAML file. |
| `-l`, `--log` | Enable writing logs to `log_filename` for this run (even if `show_log` is `false`). |
| `-t`, `--tree-only` | Output only the directory tree without file contents. |

### Examples

```cmd
# Map the current directory using default settings
project_mapper

# Map a specific directory and write to a custom file
project_mapper -d "C:\Workspaces\my_app" -o my_app_map.txt

# Export only the directory tree without file contents
project_mapper -d "C:\Workspaces\my_app" --tree-only

# Use a custom YAML config and force log file writing for this run
project_mapper -c "C:\Configs\strict_setting.yaml" -l
```

## Running from Source & Building the Executable

If you want to run Project Mapper directly with Python, run the tests, or build the standalone `.exe`:

1. **Install dependencies:**

   ```cmd
   pip install -r requirements.txt
   ```

2. **Run from source:**

   ```cmd
   python app.py
   ```

3. **Run the unit tests:**

   ```cmd
   python -m unittest discover -s tests -v
   ```

4. **Build the standalone Windows executable:**

   ```cmd
   pyinstaller --onefile --clean --name project_mapper app.py
   ```

   The compiled executable will be placed in the `dist\` folder (`dist\project_mapper.exe`).

## Important Notes

- Project Mapper does not connect directly to AI services and does not require an AI API key. It prepares a text file for you to share manually.
- AI chat interfaces have their own file-size limits, context limits, and usage restrictions.
- Large projects may generate large output files. Adjust `max_input_size_kb`, `max_output_size_kb`, or use `--tree-only` as needed.
- When `show_log` is `true`, logs are appended to `project_mapper.log`; clean up or rotate the log file periodically if it grows large.
- Project Mapper has currently been tested on Windows.

## Requirements

- **Standalone executable:** Windows (no separate Python installation required).
- **Running from source:** Python 3.x and dependencies listed in `requirements.txt` (`PyYAML`, plus `PyInstaller` for building executables).

## Disclaimer

Project Mapper is provided **"as is" and "as available,"** without any express or implied warranties, to the fullest extent permitted by applicable law.

There is no guarantee that the tool will work without errors, meet every user's requirements, or receive future updates, new features, bug fixes, maintenance, or technical support. The author has no obligation to continue developing or maintaining the project.

You are responsible for reviewing and verifying the output generated by Project Mapper before using or sharing it. Although the tool includes default exclusion rules, these rules are not a comprehensive security mechanism and may not exclude every sensitive file or piece of information. For example, if a private key or other sensitive information is accidentally included in `result.txt` and subsequently shared, you are responsible for checking and handling that disclosure.

To the fullest extent permitted by applicable law, the author shall not be liable for any loss, damage, or other consequences arising from the use of, inability to use, or reliance on this tool or its generated output.

## Version

Current application version: **1.1.0**

## License

Project Mapper is distributed under the **Project Mapper Custom Free Distribution License**. Free personal, internal workplace, modification, and non-commercial redistribution rights are permitted under the license terms, subject to attribution requirements and restrictions on commercial distribution or commercial benefit.

Commercial distribution or commercial benefit connected to Project Mapper requires prior written permission from the copyright holder.

The software is provided "as is", without warranty. No updates, bug fixes, technical support, or future features are guaranteed.

See the [LICENSE](LICENSE) file for the complete terms and [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) for third-party software notices.
