import json
import os
import subprocess
import tomllib
from pathlib import Path

from doc_vibecode.common import KitError, clean_env, inside, json_text, put
from doc_vibecode.install import add_block
from doc_vibecode.tools import executable


def graph_env():
    return {
        **clean_env(),
        "CODEGRAPH_TELEMETRY": "0",
        "DO_NOT_TRACK": "1",
        "CODEGRAPH_NO_DAEMON": "1",
    }


def configure(root: Path, binary: Path) -> str:
    # Apenas a distribuição pública com o contrato esperado recebe estes parâmetros.
    probe = subprocess.run(
        [str(binary), "--help"],
        cwd=root,
        env=graph_env(),
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if not all(v in probe.stdout for v in ("init", "query", "serve")):
        return "CodeGraph existente preservado. Peça à IA para conferir as ferramentas do seu provedor."
    cfg = inside(root, "codegraph.json")
    settings = json.loads(cfg.read_text()) if cfg.exists() else {}
    if settings.get("include") or settings.get("includeIgnored"):
        return "Confira as inclusões do CodeGraph existente antes de indexar o projeto."
    patterns = [
        "**/.env",
        "**/.env.*",
        "**/*.pem",
        "**/*.key",
        "**/.aws/**",
        "**/.ssh/**",
        "**/.doc-vibecode/**",
        "**/.agents/**",
        "**/.claude/**",
        "**/.codex/**",
        "docs/site/**",
        "docs/gerado/**",
    ]
    settings["exclude"] = list(dict.fromkeys([*settings.get("exclude", []), *patterns]))
    put(cfg, json_text(settings))
    command = "sync" if inside(root, ".codegraph").is_dir() else "init"
    args = [str(binary), command, str(root)]
    if command == "init":
        args.append("--local-only")
    run = subprocess.run(
        args, cwd=root, env=graph_env(), check=False, capture_output=True, timeout=240
    )
    if run.returncode:
        return "O índice de código está pendente. Execute o comando graph para tentar novamente."
    mcp = inside(root, ".mcp.json")
    conf = json.loads(mcp.read_text()) if mcp.exists() else {}
    servers = conf.setdefault("mcpServers", {})
    if "codegraph" not in servers:
        servers["codegraph"] = {"command": "sh", "args": [".doc-vibecode/doc", "mcp"]}
        put(mcp, json_text(conf))
    toml = inside(root, ".codex/config.toml")
    current = tomllib.loads(toml.read_text()) if toml.exists() else {}
    if "codegraph" not in current.get("mcp_servers", {}):
        add_block(
            root,
            ".codex/config.toml",
            '[mcp_servers.codegraph]\ncommand = "sh"\nargs = [".doc-vibecode/doc", "mcp"]',
            True,
        )
    return "Índice CodeGraph preparado. Em clientes já abertos, recarregue a sessão para descobrir o MCP."


def serve(root: Path):
    binary = executable("codegraph")
    if not binary:
        raise KitError("Prepare o CodeGraph com o comando graph.")
    os.chdir(root)
    os.execve(binary, [str(binary), "serve", "--mcp", "--no-telemetry"], graph_env())
