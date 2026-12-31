#!/bin/bash
# Execute only from the independently reviewed script blob. No Git transport.
set -euo pipefail
set +x
umask 077
ulimit -c 0
export PATH=/usr/bin:/bin
stop_history() { printf '%s\n' 'WW11D local identity, package or invocation refused' >&2; exit 9; }
repo="$HOME/ww05a-research.git"
rev=2e8623eacf868ee49b3eed13a7e775f9589e67c1
pin=571e13edea604fae1134e1ade4e34ff4c2d213940b8a199212111e215fa52ac1
[[ $EUID -ne 0 && -O "$repo" && -d "$repo" && "$(realpath -e "$repo" 2>/dev/null)" == "$repo" ]] || stop_history
perms=$(stat -c %a "$repo" 2>/dev/null) || stop_history
(( (8#$perms & 0022) == 0 )) || stop_history
cd -P -- "$repo"
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
history_git() { git --no-replace-objects -c core.hooksPath=/dev/null "$@" 2>/dev/null; }
[[ "$(history_git rev-parse --is-bare-repository)" == true && "$(history_git rev-parse --absolute-git-dir)" == "$repo" ]] || stop_history
[[ ! -e objects/info/alternates && ! -L objects/info/alternates && ! -e shallow ]] || stop_history
[[ "$(history_git rev-parse --verify "$rev^{commit}")" == "$rev" ]] || stop_history
packer=$(history_git cat-file blob "$rev:analysis/ww11d/pack.py") || stop_history
[[ "$(printf '%s\n' "$packer" | sha256sum)" == "9a75cc7a75b8522fea92e7ae9edf10158e3087bb1e93e1d777381516a016b344  -" ]] || stop_history
case "${1:-}" in
  verify) [[ $# == 1 ]] || stop_history ;;
  preflight|selftest|recover-analyze-clean|recover-technical-clean)
    [[ $# == 2 && $2 == ww11d-monitor-approved ]] || stop_history ;;
  *) stop_history ;;
esac
payload=$(python3 -ISB -c "$packer" "$rev") || stop_history
[[ "$(printf %s "$payload" | sha256sum)" == "$pin  -" ]] || stop_history
if [[ $1 == verify ]]; then
  printf '%s\n' 'WW11D public code verified'
  exit
fi
printf %s "$payload" | /usr/bin/sudo -- /usr/bin/python3 -ISB -c '
import hashlib, json, os, sys
os.chdir("/")
raw = sys.stdin.buffer.read(1048577)
if hashlib.sha256(raw).hexdigest() != "571e13edea604fae1134e1ade4e34ff4c2d213940b8a199212111e215fa52ac1":
    sys.exit("WW11D public envelope refused")
pack = json.loads(raw)
ns = {"__name__": "ww11d"}
exec(compile(pack["helper"], "<reviewed pilot>", "exec"), ns)
sys.exit(ns["main"]({"preflight":"preflight","selftest":"selftest",
                     "recover-analyze-clean":"run","recover-technical-clean":"detail"}[sys.argv[1]], pack["files"]))
' "$1"
