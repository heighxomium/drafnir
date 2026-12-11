#!/usr/bin/env fish

# Fish cannot parse POSIX shell scripts; delegate to the portable installer
# and explicitly select Fish's startup file for PATH configuration.
set -l installer_file (status --current-filename)
set -l installer_dir (dirname "$installer_file")
set -l installer_dir (cd "$installer_dir"; and pwd -P)
if test -z "$installer_dir"
    echo 'install.fish: could not locate install.sh.' >&2
    exit 1
end

exec sh "$installer_dir/install.sh" --shell fish $argv
