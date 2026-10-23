# Project Mapper

**Project Mapper** is a lightweight Windows tool that helps programmers prepare their projects for AI-assisted programming.

When you're learning to program with AI tools such as ChatGPT, Gemini, or Claude, you may want the AI to understand your existing project before asking questions or requesting changes. However, explaining your directory structure and sharing individual source files can be tedious.

Project Mapper simplifies this process by combining your project's directory tree and the contents of its readable files into a single text file. You can then upload the output to a compatible AI chat interface, allowing the AI to understand your project more easily.

## Features

- **Directory tree generation** — Displays your project structure in a readable tree format.
- **File content aggregation** — Combines the directory tree and included file contents into a single text file.
- **Configurable exclusions** — Excludes specified folders, files, and file extensions from the output.
- **Automatic configuration management** — Creates a default configuration file and repairs certain invalid settings.
- **Optional logging** — Displays detailed progress messages when logging is enabled.
- **Standalone executable** — Runs on Windows without requiring a separate Python installation.

## Getting Started

### 1. Download Project Mapper

Download `project_mapper.exe` from the [Project Mapper v1.0.4 release](https://github.com/yoelpranatawork/project_mapper/releases/tag/v1.0.4).

> Note: The v1.0.4 release will be available after it has been published.

### 2. Open Your Project Folder

Open Command Prompt or PowerShell and navigate to the root directory of the project you want to map.

For example:

```powershell
cd "C:\Path\To\Your\Project"
```

### 3. Run Project Mapper

Run the executable using its actual file path. For example, if you saved it in your Downloads folder:

```powershell
& "$HOME\Downloads\project_mapper.exe"
```

Project Mapper scans the current working directory and generates `result.txt` by default.

### 4. Share the Result with an AI Chat Tool

After the program finishes, open `result.txt`.

Upload the file to a compatible AI chat interface, such as ChatGPT, Gemini, or Claude, subject to the service's file-upload capabilities and usage limits.

The AI can then use the directory structure and included file contents as context when helping you understand, troubleshoot, or modify your project.

## Configuration

Project Mapper creates a configuration file named `project_mapper_setting.yaml` alongside the executable when it runs.

The default configuration in v1.0.4 is:

```yaml
result_filename: result.txt
show_log: false
exclude:
  folders:
    - .venv
    - venv
    - .git
    - dist
    - secrets
  files:
    - .gitignore
    - result.txt
    - README.md
    - .env
    - .env.local
    - .env.production
    - id_rsa
    - id_ed25519
  extensions:
    - .pyc
    - .log
    - .pem
    - .key
```

### Configuration Options

| Option | Description |
|---|---|
| `result_filename` | Name of the generated output file. Defaults to `result.txt`. |
| `show_log` | Set to `true` to display detailed progress messages; `false` disables them. |
| `exclude.folders` | Folder names to exclude from scanning. |
| `exclude.files` | File names to exclude from scanning. |
| `exclude.extensions` | File extensions to exclude, such as `.log` or `.pyc`. |

Folder names, file names, and extensions are matched without regard to letter case.

The output file is automatically excluded from scanning to prevent Project Mapper from including its own previous output.

### Excluding Sensitive Files

Project Mapper v1.0.4 includes default exclusions for several common sensitive files and folders, including `.env` files, private SSH key filenames, and files ending in `.pem` or `.key`.

You can customize the exclusion lists in `project_mapper_setting.yaml` to suit your project.

**Always review the generated `result.txt` before sharing it with an AI service.**

The default exclusions are safeguards, not a comprehensive secret scanner. For example:

- Credentials stored in files such as `config.json` will not automatically be excluded unless you add those filenames to the configuration.
- Sensitive files with different names or extensions may still be included.
- Private information embedded in otherwise ordinary source files may appear in the output.

Exclude any files or folders containing passwords, API keys, access tokens, private keys, personal information, or other confidential data before sharing the result.

## Command-Line Options

| Option | Description |
|---|---|
| `-h`, `--help` | Display help information. |
| `-v`, `--version` | Display the application version. |

## Important Notes

- Project Mapper does not connect directly to AI services and does not require an AI API key. It prepares a text file for you to share manually.
- AI chat interfaces have their own file-size limits, context limits, and usage restrictions.
- Large projects may generate large output files. Consider excluding unnecessary files before uploading.
- Project Mapper has currently been tested on Windows.

## Requirements

- Windows
- No separate Python installation is required when using the standalone executable.

## Disclaimer

Project Mapper is provided **“as is” and “as available,”** without any express or implied warranties, to the fullest extent permitted by applicable law.

There is no guarantee that the tool will work without errors, meet every user's requirements, or receive future updates, new features, bug fixes, maintenance, or technical support. The author has no obligation to continue developing or maintaining the project.

You are responsible for reviewing and verifying the output generated by Project Mapper before using or sharing it. Although the tool includes default exclusion rules, these rules are not a comprehensive security mechanism and may not exclude every sensitive file or piece of information. For example, if a private key or other sensitive information is accidentally included in `result.txt` and subsequently shared, you are responsible for checking and handling that disclosure.

To the fullest extent permitted by applicable law, the author shall not be liable for any loss, damage, or other consequences arising from the use of, inability to use, or reliance on this tool or its generated output.

## Version

Current application version: **1.0.4**

## License

See the [LICENSE](LICENSE) file for licensing terms.
