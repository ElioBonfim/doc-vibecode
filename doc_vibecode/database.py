"""Coleta de metadados. O processo que se conecta recebe apenas o acesso selecionado."""

import json
import sys

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from doc_vibecode.common import KIT, KitError

TYPES = {
    "r": "tabela",
    "p": "tabela particionada",
    "v": "view",
    "m": "view materializada",
    "f": "tabela externa",
}


def target(dsn: str, allowed: str = "") -> dict:
    if not dsn.startswith(("postgres://", "postgresql://")) or "${" in dsn:
        raise KitError("Configure uma URL PostgreSQL válida para o serviço.")
    try:
        params = conninfo_to_dict(dsn)
    except psycopg.Error:
        raise KitError("Confira o formato da conexão PostgreSQL.") from None
    host = params.get("host", "")
    if (
        not host
        or "," in host
        or (host not in {"localhost", "127.0.0.1", "::1"} and host != allowed)
    ):
        raise KitError(
            "Confirme o ambiente e configure host_autorizado em .doc-vibecode/projeto.toml."
        )
    permitted = {
        "host",
        "port",
        "dbname",
        "user",
        "password",
        "sslmode",
        "application_name",
    }
    if params.keys() - permitted:
        raise KitError(
            "Use uma URL de leitura dedicada, apenas com host, porta, banco, usuário, senha e modo TLS."
        )
    if host not in {"localhost", "127.0.0.1", "::1"} and not host.startswith("/"):
        if params.get("sslmode", "verify-full") not in (
            "verify-full",
            "verify-ca",
            "require",
        ):
            raise KitError("A conexão remota precisa usar TLS.")
        params.setdefault("sslmode", "verify-full")
    return params


def collect(params: dict, schema: str) -> dict:
    with psycopg.connect(
        **params,
        connect_timeout=5,
        options="-c default_transaction_read_only=on -c statement_timeout=8000",
        row_factory=dict_row,
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL search_path = pg_catalog")
        if conn.execute(
            "SELECT rolsuper OR rolbypassrls AS privilegiado FROM pg_roles WHERE rolname=current_user"
        ).fetchone()["privilegiado"]:
            raise KitError(
                "Configure um papel de leitura sem superusuário ou BYPASSRLS."
            )
        src = (KIT / "assets/catalogo-pg.sql").read_text()
        query = (
            src[src.index("WITH alvo AS") : src.rindex("COMMIT;")]
            .strip()
            .removesuffix(";")
        )
        query = query.replace(":'schema'", "%(schema)s::text")
        security = json.loads(
            next(iter(conn.execute(query, {"schema": schema}).fetchone().values()))
        )
        if not security["schema_visivel"]:
            raise KitError("O schema está ausente ou o papel não tem acesso.")
        tables = {}
        for row in conn.execute(
            """
            SELECT c.oid,c.relname,c.relkind,a.attname,format_type(a.atttypid,a.atttypmod) AS tipo,
                   NOT a.attnotnull AS nullable, a.atthasdef AS possui_default
              FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
              LEFT JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
             WHERE n.nspname=%s AND c.relkind IN ('r','p','v','m','f')
             ORDER BY c.relname,a.attnum
        """,
            (schema,),
        ):
            name = f"{schema}.{row['relname']}"
            t = tables.setdefault(
                name,
                {
                    "name": name,
                    "type": TYPES[row["relkind"]],
                    "columns": [],
                    "constraints": [],
                    "indexes": [],
                },
            )
            if row["attname"] is not None:
                t["columns"].append(
                    {
                        "name": row["attname"],
                        "type": row["tipo"],
                        "nullable": row["nullable"],
                        "possui_default": row["possui_default"],
                    }
                )
        relations = []
        for row in conn.execute(
            """
          SELECT c.relname,k.conname,k.contype,k.confupdtype,k.confdeltype,
                 rn.nspname AS refschema, rc.relname AS refnome,
                 ARRAY(SELECT attname FROM unnest(k.conkey) WITH ORDINALITY x(num,ord)
                       JOIN pg_attribute a ON a.attrelid=k.conrelid AND a.attnum=x.num ORDER BY ord) AS cols,
                 ARRAY(SELECT attname FROM unnest(k.confkey) WITH ORDINALITY x(num,ord)
                       JOIN pg_attribute a ON a.attrelid=k.confrelid AND a.attnum=x.num ORDER BY ord) AS refs
            FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace
            LEFT JOIN pg_class rc ON rc.oid=k.confrelid LEFT JOIN pg_namespace rn ON rn.oid=rc.relnamespace
           WHERE n.nspname=%s ORDER BY c.relname,k.conname
        """,
            (schema,),
        ):
            name = f"{schema}.{row['relname']}"
            if name not in tables:
                continue
            kind = {
                "p": "PRIMARY KEY",
                "u": "UNIQUE",
                "f": "FOREIGN KEY",
                "c": "CHECK",
                "x": "EXCLUDE",
            }.get(row["contype"], row["contype"])
            tables[name]["constraints"].append(
                {"name": row["conname"], "type": kind, "columns": row["cols"]}
            )
            if kind == "FOREIGN KEY":
                actions = {
                    "a": "NO ACTION",
                    "r": "RESTRICT",
                    "c": "CASCADE",
                    "n": "SET NULL",
                    "d": "SET DEFAULT",
                }
                relations.append(
                    {
                        "table": name,
                        "columns": row["cols"],
                        "parent_table": f"{row['refschema']}.{row['refnome']}",
                        "parent_columns": row["refs"],
                        "on_update": actions[row["confupdtype"]],
                        "on_delete": actions[row["confdeltype"]],
                        "origin": "FK física",
                    }
                )
        for row in conn.execute(
            """
          SELECT c.relname,ic.relname AS indexname,i.indisunique,
            ARRAY(SELECT coalesce(a.attname::text,'(expressão)') FROM unnest(i.indkey) WITH ORDINALITY x(num,ord)
              LEFT JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum=x.num ORDER BY ord) AS cols
          FROM pg_index i JOIN pg_class c ON c.oid=i.indrelid JOIN pg_class ic ON ic.oid=i.indexrelid
          JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=%s ORDER BY c.relname,ic.relname
        """,
            (schema,),
        ):
            t = tables.get(f"{schema}.{row['relname']}")
            if t is not None:
                t["indexes"].append(
                    {
                        "name": row["indexname"],
                        "columns": row["cols"],
                        "unique": row["indisunique"],
                    }
                )
        # Expressões e argumentos de gatilhos podem conter literais privados.
        for p in security["politicas"]:
            for key in ("expressao_using", "expressao_check"):
                p["possui_" + key] = p.pop(key) is not None
        for g in security["gatilhos"]:
            g.pop("definicao", None)
        return {
            "tables": list(tables.values()),
            "relations": relations,
            "security": security,
        }


if __name__ == "__main__":
    req = json.load(sys.stdin)
    try:
        print(json.dumps(collect(target(req["dsn"], req["host"]), req["schema"])))
    except KitError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
    except (ValueError, psycopg.Error, OSError):
        print(
            "Falha ao ler o banco. Confira host, papel de leitura, acesso ao schema e conexão.",
            file=sys.stderr,
        )
        sys.exit(2)
