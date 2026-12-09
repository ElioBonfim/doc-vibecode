#!/bin/sh
set -eu
kit=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
project=${1:-"$PWD"}
if [ "$#" -gt 0 ]; then shift; fi
base=${XDG_DATA_HOME:-"$HOME/.local/share"}/doc-vibecode
if command -v uv >/dev/null 2>&1; then
  uv=$(command -v uv)
else
  uv="$base/bin/uv-0.11.28"
  if [ ! -x "$uv" ]; then
    case "$(uname -s)/$(uname -m)" in
      Darwin/arm64) platform=aarch64-apple-darwin; digest=33540eb7c883ab857eff79bd5ac2aa31fe27b595abecb4a9c003a2c998447232 ;;
      Darwin/x86_64) platform=x86_64-apple-darwin; digest=2ad79983127ffca7d77b77ce6a24278d7e4f7b817a1acf72fea5f8124b4aac5e ;;
      Linux/aarch64) platform=aarch64-unknown-linux-gnu; digest=03e9fe0a81b0718d0bc84625de3885df6cc3f89a8b6af6121d6b9f6113fb6533 ;;
      Linux/x86_64) platform=x86_64-unknown-linux-gnu; digest=e490a6464492183c5d4534a5527fb4440f7f2bb2f228162ad7e4afe076dc0224 ;;
      *) echo 'Use macOS, Linux ou WSL2 para preparar o kit.' >&2; exit 1 ;;
    esac
    mkdir -p "$base/bin"
    tmp=$(mktemp -d "$base/bin/instalar.XXXXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL "https://github.com/astral-sh/uv/releases/download/0.11.28/uv-$platform.tar.gz" -o "$tmp/uv.tar.gz"
    if command -v sha256sum >/dev/null 2>&1; then
      actual=$(sha256sum "$tmp/uv.tar.gz")
    else
      actual=$(shasum -a 256 "$tmp/uv.tar.gz")
    fi
    [ "${actual%% *}" = "$digest" ] || { echo 'Falha na verificação do instalador.' >&2; exit 1; }
    tar -xzf "$tmp/uv.tar.gz" -C "$tmp" "uv-$platform/uv"
    mv "$tmp/uv-$platform/uv" "$uv"
  fi
fi
"$uv" sync --locked --project "$kit" --python 3.13 --no-dev
exec "$kit/.venv/bin/python" "$kit/run.py" --project "$project" init "$@"
