# Trabalhar no Doc VibeCode

A instalação para alunos começa no [README](README.md#como-usar). A implementação da skill está em [skills/doc-vibecode/SKILL.md](skills/doc-vibecode/SKILL.md). O [PRD](docs/planejamento/PRD-doc-vibecode.md) descreve o produto e os cenários de aceite.

Use Python 3.13 e o lock do uv. Rode `uv run --locked python -m unittest discover -s tests -v` antes de publicar. Ao mudar a instalação, valide também um primeiro projeto, um segundo projeto no mesmo computador e a repetição no segundo projeto. Versione os artefatos públicos sem dados de clientes, URLs com acesso embutido ou credenciais.
