import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from dotenv import dotenv_values

from doc_vibecode.common import CONTROL, KIT, KitError, clean_env, inside
from doc_vibecode.database import target

IGNORE = {
    "node_modules",
    "vendor",
    "dist",
    "build",
    "target",
    "coverage",
    "__pycache__",
    "docs",
    "venv",
    "Pods",
}
CODE = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".py",
    ".go",
    ".rb",
    ".rs",
    ".sql",
    ".prisma",
    ".vue",
    ".svelte",
}
SOURCE = re.compile(r"""(?:\.from|\.rpc|functions\.invoke)\(\s*['"]([\w.-]+)['"]""")
ID = re.compile(r"^[\w.-]+$")


def sources(root: Path) -> list[Path]:
    result = []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and d not in IGNORE
            and not (Path(base) / d).is_symlink()
        )
        for name in sorted(files):
            path = Path(base) / name
            if (
                not path.is_symlink()
                and not name.startswith(".")
                and (
                    path.suffix in CODE
                    or name
                    in {
                        "config.toml",
                        "config.jsonc",
                        "package.json",
                        "pyproject.toml",
                        "go.mod",
                        "Cargo.toml",
                    }
                )
            ):
                result.append(path.relative_to(root))
    return sorted(result)


def read_code(root: Path, p: Path) -> str:
    f = inside(root, p)
    if f.stat().st_size > 1_000_000:
        return ""
    return f.read_text(errors="replace")


def models(text: str, source: str) -> tuple[list, list]:
    tables, edges = [], []
    for match in re.finditer(r"(?ms)^\s*model\s+(\w+)\s*\{(.*?)^\s*\}", text):
        model, body = match.groups()
        mapped = re.search(r'@@map\("([^"]+)"\)', body)
        schema = re.search(r'@@schema\("([^"]+)"\)', body)
        rows = []
        fields = {}
        links = []
        for line in body.splitlines():
            m = re.match(r"\s*(\w+)\s+([\w]+)(\[\]|\?)?(.*)", line.split("//")[0])
            if not m:
                continue
            key, typ, modifier, rest = m.groups()
            physical = re.search(r'(?<!@)@map\("([^"]+)"\)', rest)
            fields[key] = physical[1] if physical else key
            rel = re.search(
                r"@relation\([^\n]*?fields\s*:\s*\[([^\]]+)\][^\n]*?references\s*:\s*\[([^\]]+)\]",
                rest,
            )
            if rel:
                links.append((typ, rel[1], rel[2]))
            rows.append(
                {
                    "name": fields[key],
                    "type": typ + (modifier or ""),
                    "nullable": modifier == "?",
                    "key": key,
                }
            )
        name = (schema[1] + "." if schema else "") + (mapped[1] if mapped else model)
        tables.append(
            {
                "name": name,
                "model": model,
                "type": "modelo Prisma",
                "columns": rows,
                "constraints": [],
                "indexes": [],
                "source": source,
                "fields": fields,
            }
        )
        for typ, cols, refs in links:
            edges.append(
                {
                    "table": name,
                    "columns": [
                        fields.get(x.strip(), x.strip()) for x in cols.split(",")
                    ],
                    "parent_table": typ,
                    "parent_columns": [x.strip() for x in refs.split(",")],
                    "origin": "Prisma (declarada)",
                    "source": source,
                }
            )
    return tables, edges


def config(root: Path) -> dict:
    file = inside(root, CONTROL + "/projeto.toml")
    return tomllib.loads(file.read_text()) if file.exists() else {"html": "essencial"}


def scan(root: Path) -> dict:
    files = sources(root)
    cfg = config(root)
    services = cfg.get("servicos") or []
    if not services:
        paths = {
            p.parent.as_posix()
            for p in files
            if p.name in ("package.json", "pyproject.toml", "go.mod", "Cargo.toml")
        }
        services = [{"pasta": s} for s in sorted(paths | {"."})]
    report = {
        "modules": [],
        "services": [],
        "functions": [],
        "usages": [],
        "models": [],
        "logical_relations": [],
        "migrations": [],
        "sources": len(files),
    }
    for svc in services:
        folder = inside(root, svc.get("pasta", ".")).relative_to(root).as_posix()
        if any(s["folder"] == folder for s in report["services"]):
            raise KitError("Há serviços com a mesma pasta na configuração.")
        report["services"].append(
            {
                "folder": folder,
                "manifests": [
                    p.as_posix()
                    for p in files
                    if p.parent.as_posix() == folder
                    and p.suffix not in CODE
                    and not p.name.startswith("config.")
                ],
                "files": 0,
            }
        )
    for p in files:
        s = service_for(p, report["services"])
        if s is None:
            continue
        s["files"] += 1
        rel = p.as_posix()
        filename = inside(root, p)
        if filename.stat().st_size <= 1_000_000:
            raw = filename.read_bytes()
            symbols = []
            if p.suffix == ".py":
                try:
                    symbols = [
                        n.name
                        for n in ast.parse(raw).body
                        if isinstance(
                            n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
                        )
                    ]
                except (ValueError, SyntaxError):
                    pass
            elif p.suffix in {".js", ".mjs", ".jsx", ".ts", ".tsx"}:
                symbols = re.findall(
                    r"(?m)^\s*(?:export\s+(?:default\s+)?)?(?:async\s+)?(?:class|function|interface)\s+([\w$]+)",
                    raw.decode(errors="replace"),
                )
            mod = {
                "file": rel,
                "service": s["folder"],
                "symbols": symbols,
                "digest": hashlib.sha256(raw).hexdigest(),
            }
            if p.name == "package.json":
                declared = json.loads(raw).get("scripts", {})
                mod["scripts"] = [
                    k for k in sorted(declared) if re.fullmatch(r"[\w:-]+", k)
                ]
            report["modules"].append(mod)
        if p.suffix == ".sql":
            report["migrations"].append(rel)
        if p.suffix == ".prisma":
            ts, ls = models(read_code(root, p), rel)
            report["models"].extend(ts)
            report["logical_relations"].extend(ls)
        if p.suffix in {".ts", ".tsx", ".js", ".jsx", ".py", ".vue", ".svelte"}:
            text = read_code(root, p)
            for num, line in enumerate(text.splitlines(), 1):
                for m in SOURCE.finditer(line):
                    kind = (
                        "invoca"
                        if "functions.invoke" in m[0]
                        else ("rpc" if ".rpc" in m[0] else "tabela")
                    )
                    report["usages"].append(
                        {"file": rel, "line": num, "kind": kind, "name": m[1]}
                    )
        if p.parent.name == "supabase" and p.name == "config.toml":
            opts = tomllib.loads(read_code(root, p)).get("functions", {})
            for name, settings in opts.items():
                if not ID.fullmatch(name):
                    continue
                entry = inside(
                    root,
                    p.parent
                    / str(settings.get("entrypoint", f"functions/{name}/index.ts")),
                )
                report["functions"].append(
                    {
                        "name": name,
                        "file": entry.relative_to(root).as_posix(),
                        "present": entry.is_file(),
                        "jwt": settings.get("verify_jwt"),
                        "deploy": "não verificado",
                    }
                )
    known = {f["file"] for f in report["functions"]}
    for p in files:
        if (
            p.name in ("index.ts", "index.js")
            and p.parent.parent.parts[-2:] == ("supabase", "functions")
            and p.as_posix() not in known
        ):
            report["functions"].append(
                {
                    "name": p.parent.name,
                    "file": p.as_posix(),
                    "present": True,
                    "jwt": None,
                    "deploy": "não verificado",
                }
            )
    for edge in report["logical_relations"]:
        svc = service_for(Path(edge["source"]), report["services"])
        matches = [
            m
            for m in report["models"]
            if m["model"] == edge["parent_table"]
            and service_for(Path(m["source"]), report["services"]) == svc
        ]
        if len(matches) == 1:
            edge["parent_table"] = matches[0]["name"]
            edge["parent_columns"] = [
                matches[0]["fields"].get(x, x) for x in edge["parent_columns"]
            ]
    return report


def service_for(path: Path, services: list) -> dict | None:
    return max(
        (s for s in services if path.is_relative_to(s["folder"])),
        key=lambda s: len(Path(s["folder"]).parts),
        default=None,
    )


def databases(root: Path, report: dict, live: bool) -> tuple[list, list]:
    cfg = config(root)
    physical = []
    issues = []
    options = {str(Path(s.get("pasta", "."))): s for s in cfg.get("servicos", [])}
    for service in report["services"]:
        folder = service["folder"]
        opt = options.get(folder, {})
        env_name = opt.get("ambiente", "development")
        if not ID.fullmatch(env_name):
            raise KitError("Nome de ambiente inválido.")
        base = inside(root, folder)
        keys = [opt.get("variavel", "DOC_VIBECODE_DB_URL"), "DATABASE_URL"]
        values = {}
        candidates = (
            ".env",
            ".env.local",
            f".env.{env_name}",
            f".env.{env_name}.local",
        )
        for filename in candidates:
            f = inside(base, filename)
            if f.is_file() and not f.is_symlink():
                for k, v in dotenv_values(f, interpolate=False).items():
                    if k in keys and v:
                        values[k] = v
        for k in keys:
            if k in os.environ and (
                len(report["services"]) == 1 or opt.get("variavel") == k
            ):
                values[k] = os.environ[k]
        dsn = next((values[k] for k in keys if values.get(k)), "")
        if not dsn:
            if any(
                service_for(Path(m["source"]), report["services"]) == service
                for m in report["models"]
            ) or opt.get("schemas"):
                issues.append(
                    {
                        "service": folder,
                        "status": "Apenas declarado. Configure DOC_VIBECODE_DB_URL com acesso de leitura e execute sync.",
                    }
                )
            continue
        schema_list = opt.get("schemas", ["public"])
        if not isinstance(schema_list, list) or not all(
            isinstance(s, str) and ID.fullmatch(s) for s in schema_list
        ):
            raise KitError("schemas deve ser uma lista de nomes de schema.")
        for schema in schema_list:
            try:
                target(dsn, opt.get("host_autorizado", ""))
                if not live:
                    continue
                q = {
                    "dsn": dsn,
                    "schema": schema,
                    "host": opt.get("host_autorizado", ""),
                }
                proc = subprocess.run(
                    [sys.executable, "-m", "doc_vibecode.database"],
                    input=json.dumps(q),
                    check=False,
                    capture_output=True,
                    text=True,
                    env=clean_env(),
                    cwd=KIT,
                    timeout=25,
                )
                if proc.returncode:
                    msg = (
                        proc.stderr.strip()
                        if proc.returncode == 2 and len(proc.stderr) < 180
                        else "O coletor falhou. Confira o acesso de leitura."
                    )
                    raise KitError(msg)
                physical.append(
                    {"service": folder, "schema": schema, **json.loads(proc.stdout)}
                )
            except (KitError, subprocess.TimeoutExpired) as exc:
                issues.append(
                    {
                        "service": folder,
                        "schema": schema,
                        "status": str(exc)
                        if isinstance(exc, KitError)
                        else "Tempo de conexão esgotado.",
                    }
                )
    return physical, issues
