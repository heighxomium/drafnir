# Drafnir

test

A Python 3.9+ command-line tool for finding and fetching `SKILL.md` files from GitHub repositories. Add a repository as a source, browse the skills it contains, and fetch a skill when you need it. Drafnir ships with no skills of its own.

Came from name "Draupnir", named it Drafnir because I thought it was cool.

It uses Python's standard library at runtime. Downloaded files are never executed by Drafnir.

## Features

- Discover `SKILL.md` files in public or private GitHub repositories.
- Fetch a chosen skill and its companion files on demand.
- Pin source metadata to a Git commit and report provenance.
- Produce machine-readable JSON for agent workflows, or human-readable output for interactive use.
- Keep downloaded skills and source metadata in a user or project-local directory.

## Install

### One-line install

Run the line for your shell. It clones Drafnir, installs it, saves the PATH setup for future sessions, and updates PATH in the current terminal. The next command can be `drafnir` or `drafnir -m`.

**Bash, Zsh, `sh`/Dash:**

```sh
git clone --depth 1 https://github.com/Heighxomium/drafnir.git "$HOME/.drafnir-installer" && sh "$HOME/.drafnir-installer/install.sh" && export PATH="$HOME/.local/bin${PATH:+:$PATH}"
```

**Fish:**

```fish
git clone --depth 1 https://github.com/Heighxomium/drafnir.git "$HOME/.drafnir-installer"; and sh "$HOME/.drafnir-installer/install.sh" --shell fish; and set -gx PATH "$HOME/.local/bin" $PATH
```

Then use either output mode:

```sh
drafnir       # AI-friendly JSON mode (default)
drafnir -m    # human-readable mode
```

These clone commands are for a fresh install; the target directory must not already exist. If you already have a checkout, run `sh install.sh && export PATH="$HOME/.local/bin${PATH:+:$PATH}"` from Bash/Zsh/`sh`/Dash, or `sh install.sh --shell fish; and set -gx PATH "$HOME/.local/bin" $PATH` from Fish.

The installer supports Linux, macOS, BSD, and Termux with Python 3.9 or newer. It creates a virtual environment at `~/.drafnir-venv` and places the `drafnir` command in `~/.local/bin`. It adds that directory to the detected shell's startup files: Bash (`.bashrc` and its active login file), Zsh (`.zshrc`), Fish (`.config/fish/config.fish`), or POSIX `sh`/Dash (`.profile`). By default, it detects the shell from `$SHELL`; use `--shell SHELL` to override detection or `--no-shell-config` to skip startup-file edits. If Python's `venv` support is not installed on your system, install the corresponding OS package (for example, `python3-venv`) and retry.

### With pipx

```sh
pipx install drafnir
```

Or install directly from GitHub:

```sh
pipx install git+https://github.com/Heighxomium/drafnir
```

### Manual installation

Create and activate a virtual environment, then install the checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e .
```

In Fish, activate with `source .venv/bin/activate.fish` instead of the POSIX `.` command.

## Quick start

Add a GitHub repository, list its skills, and fetch one:

```sh
drafnir add-source https://github.com/owner/repo
drafnir list
drafnir get python-skill
```

`use` is an alias for `get`. To prepare an instruction for an AI coding assistant:

```sh
drafnir run \
  --skill python-skill \
  --target script.py \
  --task "add input validation"
```

Beginner shorthand:

```sh
drafnir edit script.py python-skill --task "add input validation"
```

`run` and `edit` fetch the skill and return an instruction; they do not modify the target file.

## Commands

| Command | Description |
| --- | --- |
| `add-source URL` | Validate and scan a GitHub repository, then save it as a source. |
| `list` | List skills from saved sources. Use `--sync` to refresh sources or `--chat` for a Markdown-style list. |
| `sync` | Refresh all saved sources. |
| `get SKILL` / `use SKILL` | Fetch a skill and its files locally. |
| `run --skill NAME --target FILE --task TEXT` | Fetch a skill and return an AI-ready instruction. |
| `edit TARGET SKILL --task TEXT` | Shorthand for preparing an instruction with a target file. |
| `status` | Show saved sources, skill counts, and the storage location. |
| `remove-source URL --force` | Remove a source. Downloaded files are kept until pruned. |
| `prune` | Remove downloads and metadata for skills that are no longer active. |
| `chat-prompt` | Print a safe, copyable prompt for using Drafnir in a web chat. |

Useful options:

- `--ref REF` on `add-source` or `sync` selects a branch, tag, or commit.
- `--source SOURCE` selects a source when skill names are ambiguous.
- `--force` allows fetching a skill larger than 10 MB.
- `--agent codex`, `--agent claude`, or `--agent deepseek` on `run` selects a built-in copy location; `--copy-to PATH` chooses a custom location.
- `--project` stores data in `.drafnir` in the current directory. The equivalent environment variable is `DRAFNIR_PROJECT=1`.

Run `drafnir --help` for a compact command overview.

## Output modes

AI mode is the default. By default, commands return one JSON object with `ok`, version and command fields, plus `data` or `error` and provenance where applicable. The `list --chat` option instead prints a Markdown-style list. AI mode does not prompt; errors return a non-zero exit status. Running bare `drafnir` returns JSON help.

For interactive, human-readable output, use `--manual` or `-m` before or after a command:

```sh
drafnir --manual list
drafnir list --manual
```

Explicit AI spellings are also available: `--ai`, `-ai`, or `ai` before a command. `drafnir --ai get python-skill` includes a `read_this_file` path so an agent can read the fetched skill.

## Sources, authentication, and storage

Only HTTPS GitHub repository URLs are accepted. A trailing slash and `.git` suffix are normalized. Public repositories need no token. For private repositories, Drafnir checks `GITHUB_TOKEN`, `GH_TOKEN`, and then `gh auth login` credentials. A `--token` option is available on `add-source`, `sync`, `get`, `use`, and `run`. Tokens are used for requests and are never saved.

Sources and downloaded skills are stored under `~/.drafnir` by default. Set `DRAFNIR_HOME` to use another location; it takes precedence over project mode. Use `--project` or `DRAFNIR_PROJECT=1` to store data in the current directory's `.drafnir` folder.

## Safety and current limits

- Drafnir fetches GitHub content pinned to a commit SHA recorded in its manifest.
- Downloaded scripts are listed when applicable, but never run.
- Fetching a skill larger than 10 MB requires `--force`.
- Root-level `SKILL.md` files use the repository name. Generic container folders such as `skills`, `docs`, and `examples` are skipped; duplicate skill folder names receive numeric suffixes.
- `--agent` deployment is a simple directory copy, not a full agent-specific integration.
- GitHub's truncated recursive tree responses do not currently have a fallback scan. Sync reports changes by skill name and content; it does not report path moves as a distinct change type.
- Frontmatter parsing supports plain, single-line `name` and `description` fields only.

Always review downloaded skill instructions before using them.

## Tests

Run the local test suite with:

```sh
python3 -m unittest discover -s tests -v
```

Tests use local fixtures and do not require the example upstream repository or GitHub API access. Installer tests check POSIX shell parsing and PATH setup; Fish syntax validation runs when Fish is installed.
