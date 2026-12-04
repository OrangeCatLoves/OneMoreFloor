#!/usr/bin/env bash
# Sends the project from this laptop to the home PC, where the owner playtests on the RTX 3060 and art is built.
# One-way: the laptop is the source of truth. Only files that changed are sent, and files deleted
# here are deleted there. Unity's Library folder on the home PC is left alone.
# Exception: a .meta file that Unity on the home PC created for an asset this laptop also has is copied
# back here instead of deleted, so the asset keeps its ID on both machines.
# Anything else built on the home PC must be fetched with tools/homepc/pull.sh before the next sync.
# As a safety net, files made or changed on the home PC since the last sync are kept (and listed), not deleted
# or overwritten; --discard-pc-changes deletes them, or overwrites them with this laptop's copies.
#
# Usage, from the project root in Git Bash:  tools/homepc/sync.sh [--discard-pc-changes]
# Needs the "homepc" host in ~/.ssh/config (see docs/PROJECT_CONTEXT.md, section 11).
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"
source tools/homepc/common.sh
SYNC_DIRS=(Assets Packages ProjectSettings docs tools art-source)
SYNC_MARKER='C:\OneMoreFloorTools\last-sync'
# The home PC's files (path, size, time) as they were when the last sync finished. A file there that differs
# from this list, or isn't on it, was made or changed on the PC since. (Times alone can't tell: files sent
# from here keep this laptop's times.)
SYNC_STATE='Temp/homepc-sync-state.txt'
discard=0
if [ "${1:-}" = "--discard-pc-changes" ]; then discard=1; fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Without this check, an unreachable home PC would look like "every file is new".
ensure_homepc_reachable

# Python's bytecode caches (Blender makes them on each machine; Git ignores them) aren't synced.
list_local_files "${SYNC_DIRS[@]}" | grep -v '/__pycache__/' | LC_ALL=C sort > "$work/local.txt" || true
list_remote_files "${SYNC_DIRS[@]}" | grep -v '/__pycache__/' | LC_ALL=C sort > "$work/remote.txt" || true

# Files that are new or different here, and files that exist only on the home PC.
LC_ALL=C comm -23 "$work/local.txt" "$work/remote.txt" | cut -f1 > "$work/send.txt"
cut -f1 "$work/local.txt" | LC_ALL=C sort > "$work/local-paths.txt"
cut -f1 "$work/remote.txt" | LC_ALL=C sort > "$work/remote-paths.txt"
LC_ALL=C comm -13 "$work/local-paths.txt" "$work/remote-paths.txt" > "$work/only-there.txt"

# When the last sync finished, by the home PC's clock (0 if it has never synced with this script).
last_sync="$(echo "\$f = '$SYNC_MARKER'; if (Test-Path \$f) { [math]::Floor(((Get-Item \$f).LastWriteTimeUtc - [datetime]'1970-01-01').TotalSeconds) } else { 0 }" | run_remote_powershell | tr -dc '0-9')"
last_sync="${last_sync:-0}"

# Unity-made .meta files for assets that exist here come back. Other files only there are deleted, unless
# they were made on the PC since the last sync (Unity or Blender output not pulled back yet): those are kept
# and listed, so they aren't lost. Pull them back with tools/homepc/pull.sh, or delete them with
# --discard-pc-changes.
: > "$work/fetch.txt"; : > "$work/delete.txt"; : > "$work/kept.txt"

# Files made or changed on the home PC since the last sync (e.g. a setup step or a bake there, not pulled back
# yet): different from the saved list, or not on it. Without a saved list (first sync), the PC's last-sync mark.
if [ -f "$SYNC_STATE" ]; then
    LC_ALL=C comm -23 "$work/remote.txt" <(LC_ALL=C sort "$SYNC_STATE") | cut -f1 | LC_ALL=C sort > "$work/pc-changed.txt"
else
    awk -F'\t' -v last="$last_sync" 'last + 0 > 0 && $3 + 0 > last + 0 { print $1 }' "$work/remote.txt" | LC_ALL=C sort > "$work/pc-changed.txt"
fi

# Those aren't overwritten with this laptop's copies: they're kept and listed.
if [ "$discard" -eq 0 ]; then
    : > "$work/send-checked.txt"
    awk -v kept="$work/kept.txt" -v send="$work/send-checked.txt" '
        FILENAME == ARGV[1] { changed[$0] = 1; next }
        { if ($0 in changed) print >> kept; else print >> send }' "$work/pc-changed.txt" "$work/send.txt"
    mv "$work/send-checked.txt" "$work/send.txt"
fi

while IFS= read -r path; do
    if [[ "$path" == *.meta ]] && grep -qxF "${path%.meta}" "$work/local-paths.txt"; then
        echo "$path" >> "$work/fetch.txt"
        continue
    fi
    if [ "$discard" -eq 0 ] && grep -qxF "$path" "$work/pc-changed.txt"; then
        echo "$path" >> "$work/kept.txt"
    else
        echo "$path" >> "$work/delete.txt"
    fi
done < "$work/only-there.txt"

send_count=$(wc -l < "$work/send.txt")
delete_count=$(wc -l < "$work/delete.txt")
fetch_count=$(wc -l < "$work/fetch.txt")

fetch_from_homepc "$work/fetch.txt"

if [ "$send_count" -gt 0 ]; then
    tar -cf - --files-from="$work/send.txt" | ssh -o BatchMode=yes -o Compression=no "$HOST" "tar -xf - -C $REMOTE_DIR" 2>/dev/null
fi

if [ "$delete_count" -gt 0 ]; then
    {
        echo "\$root = '$REMOTE_DIR'"
        while IFS= read -r path; do
            echo "Remove-Item -LiteralPath (Join-Path \$root '${path//\'/\'\'}') -Force -ErrorAction SilentlyContinue"
        done < "$work/delete.txt"
    } | run_remote_powershell > /dev/null
fi

kept_count=$(wc -l < "$work/kept.txt")
# The saved list: the PC's files now. Kept files keep their old entry (or none), so they stay protected on
# later syncs too, until they are pulled back or replaced with --discard-pc-changes.
{
    awk -F'\t' 'FILENAME == ARGV[1] { drop[$0] = 1; next } !($1 in drop)' <(cat "$work/delete.txt" "$work/send.txt" "$work/kept.txt") "$work/remote.txt"
    awk -F'\t' 'FILENAME == ARGV[1] { want[$0] = 1; next } ($1 in want)' "$work/send.txt" "$work/local.txt"
    if [ -f "$SYNC_STATE" ]; then
        awk -F'\t' 'FILENAME == ARGV[1] { want[$0] = 1; next } ($1 in want)' "$work/kept.txt" "$SYNC_STATE"
    fi
} | LC_ALL=C sort > "$work/state.txt"
mkdir -p "$(dirname "$SYNC_STATE")" && mv "$work/state.txt" "$SYNC_STATE"
# The PC's mark is only the fallback for a laptop without a saved list.
if [ "$kept_count" -eq 0 ]; then
    echo "Set-Content -LiteralPath '$SYNC_MARKER' -Value (Get-Date -Format o)" | run_remote_powershell > /dev/null
fi

echo "Sent $send_count file(s), removed $delete_count file(s) on $HOST:$REMOTE_DIR; copied back $fetch_count .meta file(s) Unity made there."
if [ "$kept_count" -gt 0 ]; then
    echo "Kept $kept_count file(s) made or changed on the home PC since the last sync, which this laptop doesn't have yet:"
    sed 's/^/  /' "$work/kept.txt" | head -20
    [ "$kept_count" -gt 20 ] && echo "  ... and $((kept_count - 20)) more"
    echo "Bring them here with tools/homepc/pull.sh <paths>, or replace them there with tools/homepc/sync.sh --discard-pc-changes."
fi
