import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from doc_vibecode.common import (
    KIT,
    VERSION,
    KitError,
    clean_env,
    git,
    inside,
    project_lock,
    put,
)
from doc_vibecode.graph import configure, serve
from doc_vibecode.install import install
from doc_vibecode.inventory import config, databases, scan
from doc_vibecode.render import MANIFEST, SNAP, publish_files, render, sync
from doc_vibecode.tools import executable
from doc_vibecode.update import update


def parser():
    p = argparse.ArgumentParser(
        prog="doc-vibecode", description="Prepare ou consulte o guia do seu projeto."
    )
    p.add_argument("--project", type=Path, default=Path.cwd())
    p.add_argument("--version", action="version", version=VERSION)
    commands = p.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--modo", choices=("essencial", "guiado", "nenhum"))
    init.add_argument("--upgrade", action="store_true")
    init.add_argument("--sem-download", action="store_true")
    init.add_argument("--codegraph-existente", action="store_true")
    for name in ("sync", "check", "doctor", "mcp", "graph", "hook-staged"):
        commands.add_parser(name)
    html = commands.add_parser("html")
    html.add_argument("--modo", choices=("essencial", "guiado", "nenhum"))
    find = commands.add_parser("find")
    find.add_argument("texto")
    tools = commands.add_parser("tools")
    tools.add_argument("nome", choices=("tbls", "codegraph", "archify", "git-cliff"))
    history = commands.add_parser("history")
    history.add_argument("--gravar", action="store_true")
    up = commands.add_parser("update")
    up.add_argument("--apply", action="store_true")
    return p


def check(root):
    manifest = inside(root, MANIFEST)
    if not manifest.is_file():
        raise KitError("Gere a documentação com sync.")
    stored = json.loads(inside(root, SNAP).read_text())
    if scan(root) != stored["code"]:
        raise KitError(
            "O código mudou desde a geração. Execute sync e revise o resultado."
        )
    expected = render(root, stored, "nenhum")
    tracked = json.loads(manifest.read_text())
    for name, data in expected.items():
        f = inside(root, name)
        if (
            hashlib.sha256(data.encode()).hexdigest() != tracked.get(name)
            or not f.is_file()
            or f.read_bytes() != data.encode()
        ):
            raise KitError(f"Documentação desatualizada em {name}. Execute sync.")
    if set(expected) != {p for p in tracked if p.startswith("docs/gerado/")}:
        raise KitError("Há documentos obsoletos. Execute sync.")
    return "Documentação conferida."


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.project.resolve()
    try:
        if not root.is_dir() or root in (Path(root.anchor), Path.home().resolve()):
            raise KitError("Abra a pasta de um projeto específico.")
        cmd = args.command
        if cmd == "hook-staged":
            from doc_vibecode.staged import check_staged

            return check_staged()
        if cmd == "mcp":
            serve(root)
        if cmd == "init":
            with project_lock(root):
                for message in install(root, args.modo, args.upgrade):
                    print(message)
                info = scan(root)
                if not args.sem_download:
                    if info["models"] or info["migrations"] or info["functions"]:
                        executable("tbls", True)
                    if info["sources"] and not args.codegraph_existente:
                        print(configure(root, executable("codegraph", True)))
                    if config(root).get("html") == "guiado":
                        executable("archify", True)
                pending = sync(root)
            for i in pending:
                print(i["service"], i["status"])
            print("Seu guia:", root / "docs/README.md")
            if config(root).get("html") != "nenhum":
                print("Seu mapa:", root / "docs/site/index.html")
        elif cmd == "doctor":
            info = scan(root)
            physical, pending = databases(root, info, True)
            print(
                f"{len(info['services'])} serviço(s), {info['sources']} arquivo(s) de código/configuração, {len(physical)} catálogo(s) lido(s)."
            )
            for i in pending:
                print(i["service"], i["status"])
            if not physical and not pending:
                print(
                    "Sem conexão de dados selecionada. O mapa de código está disponível."
                )
            print("HTML:", config(root).get("html", "essencial"))
        elif cmd == "sync":
            with project_lock(root):
                pending = sync(root)
            for i in pending:
                print(i["service"], i["status"])
            print("Documentação atualizada.")
        elif cmd == "check":
            print(check(root))
        elif cmd == "html":
            mode = args.modo or config(root).get("html", "essencial")
            with project_lock(root):
                if args.modo:
                    install(root, mode, False)
                if mode == "guiado":
                    executable("archify", True)
                snap = json.loads(inside(root, SNAP).read_text())
                publish_files(root, render(root, snap, mode))
            print(
                root / "docs/site/index.html"
                if mode != "nenhum"
                else "Somente Markdown."
            )
        elif cmd == "tools":
            print(executable(args.nome, True))
        elif cmd == "graph":
            print(configure(root, executable("codegraph", True)))
        elif cmd == "find":
            q = args.texto.casefold()
            for p in sorted(inside(root, "docs").rglob("*.md")):
                if p.is_symlink():
                    continue
                lines = inside(root, p.relative_to(root)).read_text().splitlines()
                for n, line in enumerate(lines, 1):
                    if q in line.casefold():
                        print(f"{p.relative_to(root)}:{n}: {line[:230]}")
        elif cmd == "history":
            if git(root, "rev-parse", "--verify", "HEAD").returncode:
                raise KitError("O histórico começa no primeiro commit Git.")
            binary = executable("git-cliff", True)
            data = subprocess.run(
                [str(binary), "--config", str(KIT / "assets/cliff.toml")],
                cwd=root,
                env=clean_env(),
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            if args.gravar:
                put(inside(root, "CHANGELOG.md"), data)
            else:
                print(data)
        elif cmd == "update":
            print(update(root, args.apply))
        return 0
    except (KitError, OSError, ValueError, subprocess.SubprocessError) as exc:
        # Conexões e subprocessos sensíveis nunca expõem strings de credenciais.
        print(
            str(exc)
            if isinstance(exc, KitError)
            else f"Não foi possível concluir {args.command} ({type(exc).__name__}). Confira os arquivos e execute doctor.",
            file=sys.stderr,
        )
        return 1
