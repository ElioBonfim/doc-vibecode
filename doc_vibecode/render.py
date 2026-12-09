import hashlib
import html
import json
import re
import shutil
import subprocess
import tempfile
import urllib.parse
from pathlib import Path

from doc_vibecode.common import (
    CONTROL,
    KitError,
    clean_env,
    inside,
    json_text,
    put,
)
from doc_vibecode.inventory import config, databases, scan
from doc_vibecode.tools import executable

MANIFEST = CONTROL + "/gerados.json"
SNAP = "docs/gerado/catalogo.json"


def h(value: object) -> str:
    return html.escape(str(value), quote=True)


def ref(path: str, prefix: str = "../../") -> str:
    return prefix + urllib.parse.quote(path, safe="/")


def token(*parts: str) -> str:
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]


def snapshots(root: Path, refresh: bool) -> dict:
    inv = scan(root)
    catalog, pending = databases(root, inv, True) if refresh else ([], [])
    priorfile = inside(root, SNAP)
    if priorfile.exists():
        old = json.loads(priorfile.read_text())
        seen = {(c["service"], c["schema"]) for c in catalog}
        for c in old["databases"]:
            if (c["service"], c["schema"]) not in seen and any(
                s["folder"] == c["service"] for s in inv["services"]
            ):
                catalog.append({**c, "historico": True} if refresh else c)
        if not refresh:
            pending = old["pending"]
    return {"code": inv, "databases": catalog, "pending": pending}


def groups(snapshot: dict):
    for db in snapshot["databases"]:
        label = f"{db['service']} · {db['schema']} · " + (
            "histórico" if db.get("historico") else "catálogo físico"
        )
        yield (
            db["service"] + "/" + db["schema"],
            label,
            db["tables"],
            db["relations"],
            db["security"],
        )
    inv = snapshot["code"]
    for source in sorted({m["source"] for m in inv["models"]}):
        yield (
            source,
            source + " · declarado",
            [m for m in inv["models"] if m["source"] == source],
            [e for e in inv["logical_relations"] if e["source"] == source],
            {},
        )


def source_journeys(root: Path, inv: dict) -> list:
    journeys = []
    for fn in inv["functions"]:
        for call in inv["usages"]:
            if call["kind"] == "invoca" and call["name"] == fn["name"]:
                steps = [
                    f"Chamada em {call['file']} (linha {call['line']})",
                    f"Função {fn['name']} em {fn['file']}",
                ]
                steps.extend(
                    f"{u['kind']} {u['name']} (linha {u['line']})"
                    for u in inv["usages"]
                    if u["file"] == fn["file"] and u["kind"] != "invoca"
                )
                journeys.append(
                    {
                        "name": fn["name"],
                        "steps": steps,
                        "origin": "Referências de código. Execução e deploy pendentes.",
                    }
                )
    folder = inside(root, "docs/fluxos")
    for p in sorted(folder.glob("*.json")):
        data = json.loads(inside(root, p.relative_to(root)).read_text())
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("nome"), str)
            or not isinstance(data.get("etapas"), list)
            or not all(isinstance(t, str) for t in data["etapas"])
        ):
            raise KitError(f"Revise {p.name}: use nome e uma lista de etapas em texto.")
        journeys.append(
            {
                "name": data["nome"],
                "steps": data["etapas"],
                "origin": p.relative_to(root).as_posix(),
            }
        )
    return journeys


def svg_map(db: dict, binary: Path) -> str:
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        src = d / "schema.json"
        svg = d / "schema.svg"
        src.write_text(
            json_text(
                {
                    "name": db["schema"],
                    "tables": db["tables"],
                    "relations": db["relations"],
                }
            )
        )
        run = subprocess.run(
            [str(binary), "out", "-t", "svg", "json://" + str(src), "-o", str(svg)],
            cwd=d,
            env=clean_env(),
            check=False,
            capture_output=True,
            timeout=60,
        )
        if run.returncode or not svg.is_file():
            raise KitError(
                "O tbls não conseguiu desenhar o catálogo. Confira a instalação e repita sync."
            )
        # Image context prevents scripts and external resources in an SVG from executing.
        import base64

        return (
            "data:image/svg+xml;base64," + base64.b64encode(svg.read_bytes()).decode()
        )


def guided(root: Path) -> dict:
    folder = inside(root, "docs/fluxos/modelos")
    result = {}
    for item in sorted(folder.glob("*.json")):
        item = inside(root, item.relative_to(root))
        model = json.loads(item.read_text())
        kind = model.get("diagram_type")
        if kind not in (
            "architecture",
            "sequence",
            "workflow",
            "dataflow",
            "lifecycle",
        ):
            raise KitError(f"Tipo de diagrama desconhecido em {item.name}.")
        arch = executable("archify")
        node = shutil.which("node")
        if not node or not arch:
            raise KitError(
                "Para mapas guiados Archify, instale Node e execute o comando tools archify."
            )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mapa.html"
            model.setdefault("meta", {})["output"] = out.name
            (Path(tmp) / "modelo.json").write_text(json_text(model))
            run = subprocess.run(
                [node, str(arch), "deliver", kind, "modelo.json", out.name, "--json"],
                cwd=tmp,
                env=clean_env(),
                check=False,
                capture_output=True,
                timeout=90,
            )
            if run.returncode or not out.exists():
                raise KitError(
                    f"O Archify pediu ajustes no modelo {item.name}. Valide as etapas e o layout."
                )
            page = out.read_text()
            page = re.sub(r"<link\b[^>]*https?://[^>]+>", "", page, flags=re.IGNORECASE)
            policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; connect-src 'none'">"""
            result["docs/site/mapas/" + item.stem + ".html"] = re.sub(
                r"<head\b[^>]*>",
                lambda m, policy=policy: m[0] + policy,
                page,
                count=1,
                flags=re.IGNORECASE,
            )
    return result


STYLE = """*{box-sizing:border-box}body{margin:0;background:#f7f5ed;color:#123c3b;font:16px/1.55 system-ui,sans-serif}main{max-width:65rem;margin:auto;padding:clamp(1rem,4vw,3rem)}h1{font-size:clamp(2rem,6vw,4rem);line-height:1.05;margin:.3em 0}h2{margin-top:.2em}section{background:#fffdf8;border:1px solid #cfdbd4;border-radius:12px;margin:1rem 0;padding:clamp(.85rem,3vw,1.7rem);overflow-wrap:anywhere}details{padding:.65rem 0;border-top:1px solid #d6ded8}summary{cursor:pointer;font-weight:650}a{color:#00665d}input,button{font:inherit;padding:.45rem .7rem}input{max-width:100%;border:1px solid #819a92;border-radius:5px}nav{display:flex;gap:1rem;flex-wrap:wrap}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:.4rem;border-bottom:1px solid #e3e7df}img{max-width:100%}a:focus-visible,summary:focus-visible,input:focus-visible{outline:3px solid #b15b00}code{font-size:.92em}small{color:#425c56}"""
SCRIPT = """const q=document.querySelector('#busca');function search(){const s=q.value.toLocaleLowerCase();document.querySelectorAll('[data-busca]').forEach(e=>{e.hidden=!e.textContent.toLocaleLowerCase().includes(s)})}q.addEventListener('input',search);function locate(){const e=document.getElementById(location.hash.slice(1));if(e?.tagName==='DETAILS'){q.value='';search();e.open=true;e.scrollIntoView()}}addEventListener('hashchange',locate);document.addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(a && a.hash===location.hash)locate()});locate();"""


def render(root: Path, snap: dict, mode: str) -> dict:
    inv = snap["code"]
    files = {SNAP: json_text(snap)}
    bodies = []
    md = [
        "# Inventário do projeto",
        "",
        f"Arquivos de código e configuração identificados: {inv['sources']}.",
        "",
        "## Serviços",
        "",
    ]
    for s in inv["services"]:
        md.append(
            f"- `{s['folder']}` · {s['files']} arquivos. "
            + ", ".join(f"[{p}]({ref(p)})" for p in s["manifests"])
        )
    md.extend(["", "## Onde encontrar o código", ""])
    for mod in inv["modules"]:
        line = f"- [{mod['file']}]({ref(mod['file'])})"
        if mod["symbols"]:
            line += " · " + ", ".join(mod["symbols"])
        if mod.get("scripts"):
            line += " · scripts declarados: " + ", ".join(mod["scripts"])
        md.append(line)
    md.extend(["", "## Dados", ""])
    count = 0
    for group, label, tables, relations, security in groups(snap):
        for t in tables:
            name = t["name"]
            key = token(group, name)
            count += 1
            dest = f"docs/gerado/tabelas/{key}.md"
            md.append(f"- [{name}](tabelas/{key}.md) · {label}")
            lines = [f"# {name}", "", label, "", "## Colunas", ""]
            rows = []
            for c in t["columns"]:
                nullable = "sim" if c["nullable"] else "não"
                rows.append(
                    f"<tr><td>{h(c['name'])}</td><td>{h(c['type'])}</td><td>{nullable}</td></tr>"
                )
                lines.append(f"- `{c['name']}` · {c['type']} · aceita nulo: {nullable}")
            links = []
            for e in relations:
                if name not in (e["table"], e["parent_table"]):
                    continue
                other = e["parent_table"] if name == e["table"] else e["table"]
                caption = f"{e['table']} ({', '.join(e['columns'])}) → {e['parent_table']} ({', '.join(e['parent_columns'])})"
                if "on_delete" in e:
                    caption += f" · DELETE {e['on_delete']} · UPDATE {e['on_update']}"
                known = any(v["name"] == other for v in tables)
                lines.append(
                    f"- {e['origin']}: "
                    + (f"[{caption}]({token(group, other)}.md)" if known else caption)
                )
                links.append(
                    f'<li><a href="#t-{token(group, other)}">{h(caption)}</a></li>'
                    if known
                    else f"<li>{h(caption)}</li>"
                )
            notes = [
                f"{c['type']} {c['name']} ({', '.join(c['columns'])})"
                for c in t["constraints"]
            ]
            notes.extend(
                f"Índice {x['name']} ({', '.join(x['columns'])})" for x in t["indexes"]
            )
            rawname = name.split(".", 1)[-1]
            for kind in ("rls", "politicas", "gatilhos"):
                for record in security.get(kind, []):
                    if record.get("tabela") == rawname:
                        notes.append(
                            f"{kind}: "
                            + ", ".join(
                                f"{k}={v}"
                                for k, v in sorted(record.items())
                                if k != "tabela"
                            )
                        )
            for u in inv["usages"]:
                if u["kind"] == "tabela" and u["name"] in (rawname, name):
                    notes.append(
                        f"Possível consumidor: {u['file']} · linha {u['line']}"
                    )
            lines.extend("- " + v for v in notes)
            files[dest] = "\n".join(lines) + "\n"
            bodies.append(
                f'<details data-busca id="t-{key}"><summary>{h(name)} <small>{h(label)}</small></summary><table><tr><th>Coluna</th><th>Tipo</th><th>Aceita nulo</th></tr>{"".join(rows)}</table><ul>{"".join(links)}{"".join("<li>" + h(n) + "</li>" for n in notes)}</ul></details>'
            )
    journeys = source_journeys(root, inv)
    md.extend(["", "## Funções e jornadas", ""])
    for f in inv["functions"]:
        md.append(
            f"- {f['name']} · [{f['file']}]({ref(f['file'])}) · implantação {f['deploy']}"
            if f["present"]
            else f"- {f['name']} · arquivo pendente: {f['file']}"
        )
    for j in journeys:
        md.append(
            f"- **{j['name']}** · " + " → ".join(j["steps"]) + " · " + j["origin"]
        )
    md.extend(
        ["", "## Migrations e rotinas", ""]
        + [f"- [{p}]({ref(p)})" for p in inv["migrations"]]
    )
    for db in snap["databases"]:
        md.extend("- " + r["assinatura"] for r in db["security"]["rotinas"])
    md.extend(
        ["", "## Cobertura", ""]
        + ["- " + i["service"] + " · " + i["status"] for i in snap["pending"]]
    )
    md.append(
        "Os vínculos encontrados no código descrevem referências estáticas. Verifique o fluxo com um teste antes de afirmar que foi executado."
    )
    files["docs/gerado/guia.md"] = "\n".join(md) + "\n"
    if mode == "nenhum":
        return files
    maps = guided(root) if mode == "guiado" else {}
    files.update(maps)
    diagrams = []
    binary = executable("tbls")
    if binary:
        for db in snap["databases"]:
            if 0 < len(db["tables"]) <= 80:
                diagrams.append(
                    f'<details><summary>Diagrama de {h(db["service"])} · {h(db["schema"])}</summary><img alt="Relações físicas do banco" src="{svg_map(db, binary)}"></details>'
                )
    journey_html = "".join(
        f"<details><summary>{h(j['name'])}</summary><ol>"
        + "".join(f"<li>{h(s)}</li>" for s in j["steps"])
        + f"</ol><small>{h(j['origin'])}</small></details>"
        for j in journeys
    )
    fn_html = "".join(
        f"<li>{h(f['name'])} · {h(f['file'])} · deploy {h(f['deploy'])}</li>"
        for f in inv["functions"]
    )
    map_links = "".join(
        f'<li><a href="mapas/{urllib.parse.quote(Path(p).name)}">{h(Path(p).stem)}</a></li>'
        for p in maps
    )
    coverage = "".join(
        "<li>" + h(i["service"] + " · " + i["status"]) + "</li>"
        for i in snap["pending"]
    )
    svcs = "".join(
        f"<li>{h(s['folder'])} · {s['files']} arquivos</li>" for s in inv["services"]
    )
    no_journeys = (
        "Nenhuma jornada confirmada. Cadastre as etapas em docs/fluxos/."
        if not journeys
        else ""
    )
    no_tables = (
        "Nenhuma tabela identificada. Confira a configuração de dados no guia."
        if not count
        else ""
    )
    files["docs/site/index.html"] = (
        f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'"><title>{h(root.name)} · Doc VibeCode</title><style>{STYLE}</style><main><small>Doc VibeCode</small><h1>{h(root.name)}</h1><nav><a href="#projeto">Projeto</a><a href="#dados">Dados</a><a href="#fluxos">Jornadas</a><a href="#cobertura">Cobertura</a></nav><section id="projeto"><h2>Como o projeto está dividido</h2><ul>{svcs}</ul></section><section id="dados"><h2>Mapa de dados</h2><label>Buscar tabela ou coluna <input id="busca" type="search"></label><p>{count} fichas de catálogo e modelos.</p>{no_tables}{"".join(diagrams)}{"".join(bodies)}</section><section id="fluxos"><h2>Jornadas e funções</h2>{no_journeys}{journey_html}<ul>{fn_html}{map_links}</ul></section><section id="cobertura"><h2>Origem e cobertura</h2><p>O catálogo físico descreve o banco consultado. Os modelos Prisma descrevem o código. Uma fonte histórica corresponde à última leitura que funcionou.</p><ul>{coverage}</ul><a href="../gerado/guia.md">Abrir inventário em texto</a></section></main><script>{SCRIPT}</script></html>"""
    )
    return files


def publish_files(root: Path, files: dict) -> None:
    manifest = inside(root, MANIFEST)
    old = json.loads(manifest.read_text()) if manifest.exists() else {}
    hashes = {p: hashlib.sha256(text.encode()).hexdigest() for p, text in files.items()}
    updates = {**files, MANIFEST: json_text(hashes)}
    stale = set(old) - files.keys()
    changes = {}
    for name in sorted(set(updates) | stale):
        if name != MANIFEST and not name.startswith(("docs/gerado/", "docs/site/")):
            raise KitError("Caminho inesperado no manifesto de geração.")
        dest = inside(root, name)
        previous = dest.read_bytes() if dest.is_file() else None
        nxt = updates[name].encode() if name in updates else None
        if previous == nxt:
            continue
        if (
            previous is not None
            and name != MANIFEST
            and hashlib.sha256(previous).hexdigest() != old.get(name)
        ):
            raise KitError(
                f"Há uma edição manual em {name}. Guarde a alteração antes de gerar novamente."
            )
        changes[name] = (previous, nxt)
    done = []
    try:
        for name, (before, after) in changes.items():
            dest = inside(root, name)
            if after is None:
                dest.unlink(missing_ok=True)
            else:
                put(dest, after)
            done.append(name)
    except BaseException:
        for name in reversed(done):
            before = changes[name][0]
            dest = inside(root, name)
            if before is None:
                dest.unlink(missing_ok=True)
            else:
                put(dest, before)
        raise


def sync(root: Path, live: bool = True) -> list:
    mode = config(root).get("html", "essencial")
    if mode not in ("essencial", "guiado", "nenhum"):
        raise KitError("Escolha html essencial, guiado ou nenhum.")
    snap = snapshots(root, live)
    publish_files(root, render(root, snap, mode))
    return snap["pending"]
