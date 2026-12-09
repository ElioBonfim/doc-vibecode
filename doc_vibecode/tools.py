import hashlib
import json
import os
import platform
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from doc_vibecode.common import KIT, KitError


def executable(name: str, download: bool = False) -> Path | None:
    installed = shutil.which(name) if name != "archify" else None
    if installed:
        return Path(installed)
    lock = json.loads((KIT / "assets/tools.lock.json").read_text())[name]
    system = platform.system().lower()
    machine = {"aarch64": "arm64", "x86_64": "amd64"}.get(
        platform.machine().lower(), platform.machine().lower()
    )
    item = lock["platforms"].get(f"{system}-{machine}")
    cache = (
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "doc-vibecode"
        / "tools"
        / name
    )
    target = cache / lock["version"]
    relative = target / ".entry"
    if relative.is_file():
        binary = target / relative.read_text().strip()
        if binary.is_file() and binary.resolve().is_relative_to(target.resolve()):
            return binary
    if not download:
        return None
    if not item:
        raise KitError(f"{name} precisa de instalação manual nesta plataforma.")
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        stage = Path(folder)
        archive = stage / "download"
        try:
            with (
                urllib.request.urlopen(item["url"], timeout=90) as response,
                archive.open("wb") as out,
            ):
                shutil.copyfileobj(response, out)
        except OSError as exc:
            raise KitError(
                f"Não foi possível baixar {name}. Confira a internet e repita o pedido."
            ) from exc
        with archive.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != item["sha256"]:
                raise KitError(
                    f"O download de {name} falhou na verificação de integridade."
                )
        unpack = stage / "files"
        unpack.mkdir()
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as z:
                z.extractall(unpack)
        else:
            with tarfile.open(archive) as t:
                t.extractall(unpack, filter="data")
        entries = sorted(
            (
                p
                for p in unpack.rglob("archify.mjs" if name == "archify" else name)
                if p.is_file()
            ),
            key=lambda p: (len(p.parts), str(p)),
        )
        if not entries:
            raise KitError(f"A distribuição de {name} tem formato inesperado.")
        entry = entries[0]
        entry.chmod(entry.stat().st_mode | 0o755)
        (unpack / ".entry").write_text(entry.relative_to(unpack).as_posix())
        try:
            unpack.rename(target)
        except OSError:
            if not relative.is_file():
                raise
    return target / relative.read_text().strip()
