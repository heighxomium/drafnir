#!/bin/sh
set -eu

usage() {
    cat <<'USAGE'
Usage: sh install.sh [--shell SHELL] [--no-shell-config]

Install Drafnir into an isolated virtual environment under your home directory.
The launcher is placed in ~/.local/bin. By default, the matching shell startup
file is updated so that directory is on PATH.

Supported shell names: bash, zsh, sh, dash, fish.

Options:
  --shell SHELL       Configure PATH for this shell instead of $SHELL.
  --no-shell-config   Do not edit any shell startup files.
  -h, --help          Show this help and exit.
USAGE
}

shell_name=${DRAFNIR_INSTALL_SHELL-}
configure_shell=yes

while [ "$#" -gt 0 ]; do
    case $1 in
        --shell)
            if [ "$#" -lt 2 ]; then
                printf '%s\n' 'install.sh: --shell requires a shell name.' >&2
                usage >&2
                exit 2
            fi
            shell_name=$2
            shift 2
            ;;
        --shell=*)
            shell_name=${1#--shell=}
            shift
            ;;
        --no-shell-config)
            configure_shell=no
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            printf 'install.sh: unknown option: %s\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [ -z "$shell_name" ]; then
    shell_name=${SHELL-}
fi
case ${shell_name##*/} in
    bash) shell_name=bash ;;
    zsh) shell_name=zsh ;;
    fish) shell_name=fish ;;
    sh|dash|ash|ksh|mksh|posh|busybox|'') shell_name=sh ;;
    *)
        printf 'install.sh: shell "%s" is not recognized; configuring the POSIX ~/.profile instead.\n' "${shell_name##*/}" >&2
        shell_name=sh
        ;;
esac

# Resolve the source directory without GNU-only dirname/cd options. This works
# both for "sh install.sh" and for direct execution as ./install.sh.
case $0 in
    */*) installer_path=$0 ;;
    *)
        if [ -f "$0" ]; then
            installer_path=./$0
        else
            installer_path=$(command -v "$0" 2>/dev/null || printf '%s' "$0")
        fi
        ;;
esac
case $installer_path in
    /*)
        installer_dir=${installer_path%/*}
        [ -n "$installer_dir" ] || installer_dir=/
        ;;
    *)
        installer_dir=${installer_path%/*}
        [ "$installer_dir" != "$installer_path" ] || installer_dir=.
        ;;
esac
ROOT=$(CDPATH= cd -P "$installer_dir" && pwd)

if [ -z "${HOME-}" ]; then
    printf '%s\n' 'install.sh: HOME is not set; set HOME to your home directory and retry.' >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Drafnir requires Python 3.9 or newer. Install python3, then retry.' >&2
    exit 1
fi
PYTHON=$(command -v python3)
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    printf '%s\n' 'Drafnir requires Python 3.9 or newer. Please upgrade Python 3, then retry.' >&2
    exit 1
fi

VENV_DIR=$HOME/.drafnir-venv
BIN_DIR=$HOME/.local/bin
if ! "$PYTHON" -m venv "$VENV_DIR"; then
    printf '%s\n' 'Could not create the Python virtual environment.' \
        'On some Linux distributions, install the python3-venv package and retry.' >&2
    exit 1
fi
if ! "$VENV_DIR/bin/python" -m pip install --disable-pip-version-check --force-reinstall "$ROOT"; then
    printf '%s\n' 'Could not install Drafnir into the virtual environment.' \
        'Check that this checkout is complete and that Python pip/build support is available.' >&2
    exit 1
fi

mkdir -p "$BIN_DIR"
if ! ln -sf "$VENV_DIR/bin/drafnir" "$BIN_DIR/drafnir"; then
    printf 'Could not create the launcher at %s/drafnir.\n' "$BIN_DIR" >&2
    exit 1
fi

PATH_MARKER='# >>> Drafnir PATH >>>'
add_posix_path_config() {
    path_config_file=$1
    if [ -f "$path_config_file" ] && grep -F "$PATH_MARKER" "$path_config_file" >/dev/null 2>&1; then
        return 0
    fi
    if ! {
        printf '\n%s\n' "$PATH_MARKER"
        cat <<'POSIX_PATH'
case ":${PATH-}:" in
    *:"$HOME/.local/bin":*) ;;
    *) PATH="$HOME/.local/bin${PATH:+:$PATH}" ;;
esac
export PATH
# <<< Drafnir PATH <<<
POSIX_PATH
    } >> "$path_config_file"; then
        printf 'Could not update PATH in %s. Add ~/.local/bin to PATH manually.\n' "$path_config_file" >&2
        return 1
    fi
    printf 'Configured PATH in %s\n' "$path_config_file"
}

add_fish_path_config() {
    path_config_file=$HOME/.config/fish/config.fish
    mkdir -p "$HOME/.config/fish"
    if [ -f "$path_config_file" ] && grep -F "$PATH_MARKER" "$path_config_file" >/dev/null 2>&1; then
        return 0
    fi
    if ! {
        printf '\n%s\n' "$PATH_MARKER"
        cat <<'FISH_PATH'
if not contains -- "$HOME/.local/bin" $PATH
    set -gx PATH "$HOME/.local/bin" $PATH
end
# <<< Drafnir PATH <<<
FISH_PATH
    } >> "$path_config_file"; then
        printf 'Could not update PATH in %s. Add ~/.local/bin to fish_user_paths manually.\n' "$path_config_file" >&2
        return 1
    fi
    printf 'Configured PATH in %s\n' "$path_config_file"
}

if [ "$configure_shell" = yes ]; then
    case $shell_name in
        bash)
            add_posix_path_config "$HOME/.bashrc"
            if [ -f "$HOME/.bash_profile" ]; then
                add_posix_path_config "$HOME/.bash_profile"
            elif [ -f "$HOME/.bash_login" ]; then
                add_posix_path_config "$HOME/.bash_login"
            else
                add_posix_path_config "$HOME/.profile"
            fi
            ;;
        zsh)
            add_posix_path_config "$HOME/.zshrc"
            ;;
        fish)
            add_fish_path_config
            ;;
        sh)
            add_posix_path_config "$HOME/.profile"
            ;;
    esac
else
    printf '%s\n' 'Skipped shell startup-file changes (--no-shell-config).'
fi

printf '\n%s\n' 'Installed Drafnir.' "  Virtual environment: $VENV_DIR" "  Launcher: $BIN_DIR/drafnir"
if [ "$configure_shell" = yes ]; then
    printf '%s\n' 'Restart your shell (or source the PATH file above) to use drafnir from any directory.'
else
    printf '%s\n' 'Add ~/.local/bin to PATH before running drafnir.'
fi
"$BIN_DIR/drafnir" --help
