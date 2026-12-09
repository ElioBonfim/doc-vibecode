import contextlib
import hashlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from doc_vibecode.cli import main
from doc_vibecode.common import KIT, KitError, project_lock
from doc_vibecode.database import target
from doc_vibecode.inventory import models


class KitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        env = patch.dict(
            os.environ,
            {
                "DOC_VIBECODE_KIT": str(KIT),
                "XDG_DATA_HOME": str(self.base / "cache"),
                "DATABASE_URL": "",
                "DOC_VIBECODE_DB_URL": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def project(self, name):
        p = self.base / name
        p.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(p)], check=True)
        (p / "app.py").write_text("def inicio():\n    return 1\n")
        return p

    def command(self, p, *args, expected=0):
        with (
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            code = main(["--project", str(p), *args])
        self.assertEqual(code, expected, msg=err.getvalue())
        return out.getvalue() + err.getvalue()

    def test_adoption_and_repeat(self):
        a = self.project("Projeto A")
        b = self.project("Projeto B")
        (b / "AGENTS.md").write_text("Regras do aluno\n")
        prior = b / ".git/hooks/pre-commit"
        prior.write_text("#!/bin/sh\necho preservado\n")
        prior.chmod(0o755)
        for p in (a, b):
            self.command(p, "init", "--sem-download")
            self.assertTrue((p / ".agents/skills/doc-vibecode/SKILL.md").is_file())
            self.assertTrue((p / ".github/workflows/doc-vibecode.yml").is_file())
            self.command(p, "check")

        def snapshot():
            return {
                p.relative_to(b): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in b.rglob("*")
                if p.is_file() and ".git" not in p.parts
            }

        before = snapshot()
        self.command(b, "init", "--sem-download")
        self.assertEqual(before, snapshot())
        self.assertIn("Regras do aluno", (b / "AGENTS.md").read_text())
        self.assertEqual((b / "AGENTS.md").read_text().count("doc-vibecode: início"), 1)
        self.assertIn(
            "preservado", subprocess.check_output([str(prior)], cwd=b, text=True)
        )
        self.assertFalse((a / ".git/hooks/pre-commit.antes-doc-vibecode").exists())
        self.assertIn("Projeto B", (b / "docs/site/index.html").read_text())

    def test_staging_and_stale_sources(self):
        p = self.project("staging")
        self.command(p, "init", "--sem-download")
        path = p / "docs/gerado/teste.json"
        path.write_text("{")
        subprocess.run(["git", "-C", str(p), "add", "--", str(path)], check=True)
        path.write_text("{}")
        result = subprocess.run(
            [str(p / ".git/hooks/pre-commit")],
            cwd=p,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("teste.json", result.stderr)
        self.assertEqual(
            subprocess.check_output(
                ["git", "-C", str(p), "show", ":docs/gerado/teste.json"]
            ),
            b"{",
        )
        (p / "app.py").write_text("def inicio():\n    return 2\n")
        self.command(p, "check", expected=1)
        self.command(p, "sync")
        self.command(p, "check")

    def test_physical_and_logical_are_distinct(self):
        tables, relations = models(
            (KIT / "exemplo/fontes/schema.prisma").read_text(), "schema.prisma"
        )
        self.assertEqual(len(tables), 2)
        self.assertEqual(relations[0]["columns"], ["atendente_id"])
        self.assertIn("declarada", relations[0]["origin"])
        self.assertRaises(KitError, target, "postgresql://usr:abc@remote.invalid/db")
        self.assertRaises(
            KitError, target, "postgresql://usr@localhost/db?service=prod"
        )

    def test_missing_credential_and_local_html(self):
        p = self.project("segredo")
        secret = "sentinela-que-nao-pode-vazar"
        (p / ".env").write_text(
            f"DOC_VIBECODE_DB_URL=postgresql://user:{secret}@remoto.invalid/dev\n"
        )
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DOC_VIBECODE_DB_URL", None)
            msg = self.command(p, "init", "--sem-download")
        self.assertIn("host_autorizado", msg)
        self.assertNotIn(secret, msg)
        self.assertNotIn(
            secret,
            "".join(f.read_text() for f in (p / "docs").rglob("*") if f.is_file()),
        )
        self.command(p, "html", "--modo", "nenhum")
        self.assertFalse((p / "docs/site/index.html").exists())
        self.command(p, "html", "--modo", "essencial")
        self.assertTrue((p / "docs/site/index.html").exists())

    def test_customized_skill_and_symlink(self):
        p = self.project("colisão")
        self.command(p, "init", "--sem-download")
        custom = p / ".agents/skills/doc-vibecode/SKILL.md"
        custom.write_text("Minha cópia")
        self.command(p, "init", "--sem-download", expected=1)
        self.assertEqual(custom.read_text(), "Minha cópia")
        q = self.project("com link")
        (q / "docs").symlink_to(self.base)
        self.command(q, "init", "--sem-download", expected=1)
        self.assertFalse((self.base / "README.md").exists())

    def test_lock_and_outputs(self):
        p = self.project("concorrente")
        self.command(p, "init", "--sem-download")
        with project_lock(p):
            self.command(p, "sync", expected=1)
        f = p / "docs/gerado/guia.md"
        f.write_text("Minha nota")
        self.command(p, "sync", expected=1)
        self.assertEqual(f.read_text(), "Minha nota")


if __name__ == "__main__":
    unittest.main()
