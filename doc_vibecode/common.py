"""Arquivos do kit e operações locais limitadas ao projeto escolhido."""

import fcntl
import json
import os
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
VERSION = "v0.1.0"
ORIGIN = "https://github.com/ElioBonfim/doc-vibecode"
CONTROL = ".doc-vibecode"


class KitError(Exception):
    """Pendência que o aluno pode resolver."""


def inside(root: Path, name: str | Path) -> Path:
    target = root / name
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise KitError("O caminho solicitado está fora da pasta do projeto.")
    if not target.resolve().is_relative_to(root.resolve()):
        raise KitError(
            "Um link aponta para fora do projeto. Escolha um caminho interno."
        )
    return target


def json_text(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def put(path: Path, data: str | bytes, mode: int | None = None) -> None:
    raw = data.encode() if isinstance(data, str) else data
    if path.is_symlink():
        raise KitError(f"Revise o link simbólico em {path.name} antes de continuar.")
    if path.is_file() and path.read_bytes() == raw:
        if mode:
            path.chmod(mode)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(raw)
            f.flush()
            tmp.chmod(mode or (path.stat().st_mode & 0o777 if path.exists() else 0o644))
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def clean_env() -> dict[str, str]:
    keys = (
        "PATH",
        "HOME",
        "USER",
        "LANG",
        "LC_ALL",
        "TMPDIR",
        "SYSTEMROOT",
        "SSL_CERT_FILE",
    )
    return {k: os.environ[k] for k in keys if k in os.environ}


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        env=clean_env(),
        check=False,
    )


@contextmanager
def project_lock(root: Path):
    lock = inside(root, CONTROL + "/local/lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise KitError(
                "Outra atualização está em andamento neste projeto."
            ) from exc
        yield
