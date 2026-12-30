#!/bin/zsh
# Double-click on macOS. Stop the local server with Control-C.
set -e
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src"
if ! command -v python3 >/dev/null; then
  echo "Please install Python 3.10 or newer, then run again."
  read -r
  exit 1
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' || {
  echo "Python 3.10 or newer is required."
  read -r
  exit 1
}
echo "Reel Subtitle QC local workspace / 本地工作台"
echo "Open http://127.0.0.1:8765 (single batch) or /intake (redelivery), /semantic (optional AI review) in your browser. Press Ctrl-C to stop."
exec python3 -m reelqc.web --port 8765
