import json
import os
import re
import subprocess
import sys
from pathlib import Path

from doc_vibecode.common import (
    CONTROL,
    ORIGIN,
    VERSION,
    KitError,
    clean_env,
    git,
    inside,
)


def update(root: Path, apply: bool) -> str:
    answers = inside(root, CONTROL + "/copier-answers.yml")
    if (
        not answers.is_file()
        or json.loads(answers.read_text()).get("_src_path") != ORIGIN
    ):
        raise KitError(
            "Confirme a origem oficial nas respostas do kit antes da atualização."
        )
    pin = inside(root, CONTROL + "/origem.json")
    if pin.is_file():
        ref = git(
            root,
            "ls-remote",
            "--tags",
            ORIGIN,
            f"refs/tags/{VERSION}",
            f"refs/tags/{VERSION}^{{}}",
        )
        if ref.returncode:
            raise KitError(
                "Sem acesso ao GitHub. A versão remota permanece desconhecida."
            )
        lines = ref.stdout.strip().splitlines()
        if not lines or lines[-1].split()[0] != json.loads(pin.read_text()).get("sha"):
            raise KitError(
                "A tag oficial diverge da revisão instalada. A atualização foi interrompida."
            )
    proc = subprocess.run(
        [
            str(Path(sys.executable).parent / "copier"),
            "check-update",
            "--answers-file",
            CONTROL + "/copier-answers.yml",
            "--output-format",
            "json",
        ],
        cwd=root,
        env=clean_env(),
        check=False,
        capture_output=True,
        text=True,
        timeout=75,
    )
    if proc.returncode:
        raise KitError(
            "A consulta ao repositório oficial ficou pendente. Confira a rede e tente update novamente."
        )
    state = json.loads(proc.stdout)
    if not state["update_available"]:
        return f"Kit atualizado ({VERSION})."
    tag = "v" + state["latest_version"].removeprefix("v")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise KitError("A versão encontrada não está no canal estável.")
    if not apply:
        return f"Disponível: {tag}. Atual: {VERSION}. Para revisar em uma branch local, peça update --apply."
    if (
        git(root, "status", "--porcelain").stdout.strip()
        or git(root, "rev-parse", "--verify", "HEAD").returncode
    ):
        raise KitError(
            "Para atualizar, use uma branch de trabalho limpa, com o projeto versionado."
        )
    ref = git(
        root, "ls-remote", "--tags", ORIGIN, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"
    )
    if ref.returncode or not ref.stdout.strip():
        raise KitError("Tag oficial indisponível.")
    sha = ref.stdout.strip().splitlines()[-1].split()[0]
    cached = (
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "doc-vibecode"
        / "versions"
        / tag
    )
    if not cached.exists():
        cached.parent.mkdir(parents=True, exist_ok=True)
        result = git(
            root, "clone", "--depth", "1", "--branch", tag, ORIGIN, str(cached)
        )
        if result.returncode:
            raise KitError("Não foi possível preparar a nova versão.")
    if (
        git(cached, "rev-parse", "HEAD").stdout.strip() != sha
        or git(cached, "status", "--porcelain", "--untracked-files=no").stdout.strip()
    ):
        raise KitError("A revisão da cópia local diverge da tag oficial.")
    if git(root, "switch", "-c", f"doc-vibecode/atualizar-{tag}").returncode:
        raise KitError(
            "Não foi possível abrir a branch de atualização. Confira as branches locais."
        )
    subprocess.run(
        ["sh", str(cached / "bootstrap.sh"), str(root), "--upgrade"], check=True
    )
    return "Atualização preparada na branch local. Confira o diff e as verificações antes do PR."
