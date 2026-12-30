#!/bin/bash
# Execute only from the independently reviewed script blob. No Git transport.
set -euo pipefail
set +x
umask 077
ulimit -c 0
export PATH=/usr/bin:/bin
stop_replay() { printf '%s\n' 'WW10A local identity, package or invocation refused' >&2; exit 9; }
repo="$HOME/ww05a-research.git"
rev=09c6d7beb7ef79ea594d932902c2f3e346b86236
pin=d8e5b19a2ada6cf4e20232fe7bb95caa1ce5878dacb8e66beedb81dec33277d9
[[ $EUID -ne 0 && -O "$repo" && -d "$repo" && "$(realpath -e "$repo" 2>/dev/null)" == "$repo" ]] || stop_replay
perms=$(stat -c %a "$repo" 2>/dev/null) || stop_replay
(( (8#$perms & 0022) == 0 )) || stop_replay
cd -P -- "$repo"
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
replay_git() { git --no-replace-objects -c core.hooksPath=/dev/null "$@" 2>/dev/null; }
[[ "$(replay_git rev-parse --is-bare-repository)" == true && "$(replay_git rev-parse --absolute-git-dir)" == "$repo" ]] || stop_replay
packer=$(replay_git cat-file blob "$rev:analysis/snowstudy/pack.py") || stop_replay
[[ "$(printf '%s\n' "$packer" | sha256sum)" == "e1afb6131d2e4dc78924660d5f61164eeed20fa749f4dd55936483d74692e97d  -" ]] || stop_replay
case "${1:-}" in
  event|batch)
    [[ $# == 2 && $2 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ && ! -t 0 ]] || stop_replay
    exec python3 -ISB -c "$packer" "$rev" "$pin" "$1" "$2" ;;
  verify|preflight|recover) [[ $# == 1 ]] || stop_replay ;;
  *) stop_replay ;;
esac
payload=$(python3 -ISB -c "$packer" "$rev") || stop_replay
[[ "$(printf %s "$payload" | sha256sum)" == "$pin  -" ]] || stop_replay
if [[ $1 == verify ]]; then
  printf '%s\n' 'WW10A public code verified'
  exit
fi
printf %s "$payload" | /usr/bin/sudo -- /usr/bin/python3 -ISB -c '
import hashlib, json, os, sys
os.chdir("/")
raw = sys.stdin.buffer.read(1048577)
if hashlib.sha256(raw).hexdigest() != "d8e5b19a2ada6cf4e20232fe7bb95caa1ce5878dacb8e66beedb81dec33277d9":
    sys.exit("WW10A public envelope refused")
pack = json.loads(raw)
ns = {"__name__": "ww10a"}
exec(compile(pack["helper"], "<reviewed pilot>", "exec"), ns)
sys.exit(ns["main"]({"recover":"run","preflight":"preflight"}[sys.argv[1]], pack["files"]))
' "$1"
