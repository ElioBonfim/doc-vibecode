import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from copier import run_copy

from doc_vibecode.common import (
    CONTROL,
    KIT,
    ORIGIN,
    VERSION,
    KitError,
    git,
    inside,
    json_text,
    put,
)

FOLDERS = {
    "arquitetura": (
        "Arquitetura",
        "Registre os serviços, suas responsabilidades e dependências.",
    ),
    "fluxos": (
        "Jornadas",
        "Descreva a ação do usuário, os passos, a falha possível e suas fontes.",
    ),
    "dados": ("Dados", "Explique o significado das tabelas e as relações de negócio."),
    "operacao": (
        "Como trabalhar",
        "Registre os comandos de execução e teste comprovados neste projeto.",
    ),
    "decisoes": (
        "Decisões",
        "Registre a escolha, o motivo e quando ela deve ser revista.",
    ),
    "licoes": (
        "Lições aprendidas",
        "Para cada falha, registre sintoma, causa verificada, correção e teste preventivo.",
    ),
    "planejamento": (
        "Planos",
        "Guarde aqui os requisitos e critérios de aceite aprovados.",
    ),
}
GUIDE = """Comece por [docs/README.md](docs/README.md). Consulte as tabelas e jornadas
afetadas antes de alterar o código. Use a skill `doc-vibecode` para atualizar o
mapa, conferir evidências e registrar a causa e o teste preventivo de uma falha.
"""
INDEX = """# Guia do projeto

Consulte o [inventário do projeto](gerado/guia.md) para localizar o código e os dados.
O mapa local fica em `docs/site/index.html` quando o HTML está ativado.

""" + "".join(
    f"- [{title}]({folder}/README.md)\n" for folder, (title, _) in FOLDERS.items()
)


def add_block(root: Path, relative: str, body: str, comment: bool = False) -> None:
    path = inside(root, relative)
    before = path.read_text() if path.exists() else ""
    left, right = ("# ", "") if comment else ("<!-- ", " -->")
    start, end = (
        left + "doc-vibecode: início" + right,
        left + "doc-vibecode: fim" + right,
    )
    block = f"{start}\n{body.strip()}\n{end}"
    if start in before or end in before:
        if (
            before.count(start) != 1
            or before.count(end) != 1
            or before.index(start) > before.index(end)
        ):
            raise KitError(f"Revise os marcadores de Doc VibeCode em {relative}.")
        after = (
            before[: before.index(start)]
            + block
            + before[before.index(end) + len(end) :]
        )
    else:
        after = before.rstrip("\n") + ("\n\n" if before else "") + block + "\n"
    put(path, after)


def install_hook(root: Path) -> str:
    top = git(root, "rev-parse", "--show-toplevel")
    if top.returncode or Path(top.stdout.strip()).resolve() != root:
        return (
            "Para ativar o hook, abra a raiz de um projeto Git e repita a instalação."
        )
    configured = git(root, "config", "--get", "core.hooksPath").stdout.strip()
    if configured:
        hooks = (root / configured).resolve()
        if not hooks.is_relative_to(root):
            return "Hooks externos preservados. Integre .doc-vibecode/check-staged ao pre-commit existente."
    else:
        hooks = (
            root / git(root, "rev-parse", "--git-path", "hooks").stdout.strip()
        ).resolve()
    hooks.mkdir(parents=True, exist_ok=True)
    path, prior = hooks / "pre-commit", hooks / "pre-commit.antes-doc-vibecode"
    wrapper = """#!/bin/sh
# doc-vibecode: hook local
set -eu
prior="$(dirname "$0")/pre-commit.antes-doc-vibecode"
if [ -x "$prior" ]; then "$prior" "$@"; fi
root=$(git rev-parse --show-toplevel)
check="$root/.doc-vibecode/check-staged"
if [ -x "$check" ]; then exec "$check"; fi
"""
    if (
        path.is_file()
        and not path.is_symlink()
        and path.read_bytes() == wrapper.encode()
    ):
        path.chmod(0o755)
        return "Hook ativo."
    if path.is_symlink() or prior.exists() or prior.is_symlink():
        return "Hook personalizado preservado. Integre .doc-vibecode/check-staged ao hook existente."
    previous = path.exists()
    if previous:
        os.rename(path, prior)
    try:
        put(path, wrapper, 0o755)
    except BaseException:
        if previous:
            os.rename(prior, path)
        raise
    return "Hook ativo."


def install(root: Path, mode: str | None, upgrade: bool) -> list[str]:
    manifest = inside(root, CONTROL + "/arquivos.json")
    tracked = json.loads(manifest.read_text()) if manifest.exists() else {}
    release = inside(root, CONTROL + "/release")
    if release.exists() and release.read_text().strip() != VERSION and not upgrade:
        raise KitError(
            "O projeto usa outra versão. Use a versão registrada ou peça a atualização do kit."
        )
    desired = {}
    with tempfile.TemporaryDirectory() as folder:
        run_copy(str(KIT / "templates/project"), folder, defaults=True, quiet=True)
        for file in sorted(Path(folder).rglob("*")):
            if file.is_file():
                rel = file.relative_to(folder).as_posix()
                desired[rel] = (file.read_bytes(), bool(file.stat().st_mode & 0o111))
    desired[CONTROL + "/copier-answers.yml"] = (
        json_text({"_src_path": ORIGIN, "_commit": VERSION}).encode(),
        False,
    )
    tag_commit = git(KIT, "rev-parse", "--verify", f"refs/tags/{VERSION}^{{commit}}")
    if tag_commit.returncode == 0:
        revision = tag_commit.stdout.strip()
        if git(KIT, "rev-parse", "HEAD").stdout.strip() != revision:
            raise KitError(
                "A cópia do kit não está na revisão da release. Selecione a tag publicada."
            )
        pin = inside(root, CONTROL + "/origem.json")
        if pin.is_file():
            previous_pin = json.loads(pin.read_text())
            if (
                previous_pin.get("version") == VERSION
                and previous_pin.get("sha") != revision
            ):
                raise KitError(
                    "A tag instalada mudou de revisão. Confira a publicação oficial."
                )
        desired[CONTROL + "/origem.json"] = (
            json_text({"url": ORIGIN, "version": VERSION, "sha": revision}).encode(),
            False,
        )
    for client in (".agents", ".claude"):
        for item in (KIT / "skills/doc-vibecode").rglob("*"):
            if item.is_file():
                rel = f"{client}/skills/doc-vibecode/{item.relative_to(KIT / 'skills/doc-vibecode')}"
                desired[rel] = (item.read_bytes(), False)
    hashes = {}
    for rel, (data, _) in desired.items():
        target = inside(root, rel)
        hashes[rel] = hashlib.sha256(data).hexdigest()
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() not in (
            hashes[rel],
            tracked.get(rel),
        ):
            raise KitError(
                f"Arquivo personalizado em {rel}. Revise o diff antes de atualizar."
            )
    for rel, (data, executable) in desired.items():
        put(inside(root, rel), data, 0o755 if executable else 0o644)
    put(manifest, json_text(hashes))
    config = inside(root, CONTROL + "/projeto.toml")
    if not config.exists():
        put(
            config,
            f'html = "{mode or "essencial"}"\n\n# Serviços adicionais podem ser declarados como [[servicos]].\n',
        )
    elif mode:
        text = config.read_text()
        # O campo global fica antes da primeira seção TOML.
        head, sep, tail = text.partition("\n[")
        pattern = r"(?m)^html\s*=.*$"
        head = (
            re.sub(pattern, f'html = "{mode}"', head)
            if re.search(pattern, head)
            else f'html = "{mode}"\n' + head
        )
        put(config, head + sep + tail)
    for rel, txt in {
        "docs/README.md": INDEX,
        **{
            f"docs/{key}/README.md": f"# {title}\n\n{hint}\n"
            for key, (title, hint) in FOLDERS.items()
        },
    }.items():
        target = inside(root, rel)
        if not target.exists():
            put(target, txt)
        elif rel == "docs/README.md" and "gerado/guia.md" not in target.read_text():
            add_block(root, rel, "[Inventário do projeto](gerado/guia.md)")
    add_block(root, "AGENTS.md", GUIDE)
    add_block(
        root, "CLAUDE.md", "Consulte @AGENTS.md e a skill `doc-vibecode` deste projeto."
    )
    add_block(
        root,
        ".gitignore",
        "/.doc-vibecode/local/\n/docs/site/\n.env\n.env.*\n!.env.example\n!.env.sample",
        True,
    )
    return [install_hook(root)]
