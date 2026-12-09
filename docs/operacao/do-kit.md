# Guia para quem mantém a instalação

O clone de cada versão fica em `${XDG_DATA_HOME:-$HOME/.local/share}/doc-vibecode/versions/v0.1.0`. Git, curl e tar são os utilitários de partida. O bootstrap usa o uv encontrado ou instala seu executável por usuário com SHA-256 verificado. O uv prepara Python 3.13 e as dependências do lock no clone. Ferramentas auxiliares ficam em `doc-vibecode/tools/` na mesma área de dados. Uma cópia manual fora desse caminho pode ser usada com a variável local `DOC_VIBECODE_KIT` apontando para ela.

Na raiz do projeto consumidor, execute os comandos pelo arquivo `.doc-vibecode/doc`. Por exemplo, `.doc-vibecode/doc check` confere o guia salvo.

| Comando | Uso |
| --- | --- |
| `doctor` | Testa o acesso ao catálogo e apresenta pendências saneadas. |
| `sync` | Atualiza os fatos de código e tenta ler o banco. Se falhar, identifica a última leitura disponível como histórica. |
| `check` | Compara o código e os documentos gerados com o snapshot local. Funciona no CI sem senha de produção. |
| `find pedido` | Localiza o termo nos arquivos Markdown de docs. |
| `html --modo essencial`, `guiado` ou `nenhum` | Salva a preferência e refaz a apresentação usando o catálogo já salvo. Para diagramas guiados, forneça modelos Archify em `docs/fluxos/modelos/*.json`. |
| `graph` | Prepara o índice de código e integra o MCP local. Uma nova sessão do cliente pode ser necessária. |
| `tools tbls` | Prepara o adaptador solicitado. Outros nomes aceitos são codegraph, git-cliff e archify. |
| `history` | Mostra mudanças organizadas em categorias. `history --gravar` escreve na raiz em `CHANGELOG.md`. Revise o diff. |
| `update` | Consulta a origem do kit. `update --apply` prepara a atualização solicitada em branch local de um checkout limpo. |

## Banco e monorepos

O resolvedor lê somente as chaves previstas para o serviço. A precedência, da menor para a maior, é `.env`, `.env.local`, `.env.<ambiente>`, `.env.<ambiente>.local` e ambiente do processo. O campo preferido é `DOC_VIBECODE_DB_URL`, seguido de `DATABASE_URL`. Em monorepos, prefira variáveis específicas e indique os serviços em `.doc-vibecode/projeto.toml`. Localhost é reconhecido automaticamente. Após conferir o ambiente, indique um host remoto específico:

```toml
html = "essencial"

[[servicos]]
pasta = "backend"
variavel = "CATALOGO_BACKEND_URL"
ambiente = "development"
schemas = ["public"]
host_autorizado = "banco-dev.exemplo.org"
```

Use credencial com as permissões mínimas concedidas pelo responsável. A coleta abre transação read-only e rejeita papéis com superusuário ou bypass de RLS. O trabalhador recebe o DSN pela entrada privada do subprocesso. O snapshot documenta nomes, tipos, metadados e existência de condições de política. Valores de linhas, corpos de funções e literais de políticas não fazem parte da exportação. Confira o catálogo antes de compartilhá-lo. O inventário local de Edge Functions pode ser complementado pelo agente com uma consulta autorizada de implantação.

## Hooks, falhas e atualizações

A instalação preserva documentos curados e incorpora blocos delimitados às instruções locais. Hooks Git existentes compatíveis são encadeados. Se houver um diretório global de hooks, o instalador explica como integrar o verificador local. O hook lê os JSONs em staging. A action do projeto compara o inventário e os textos gerados. O arquivo HTML é reconstruível e não precisa ser commitado.

Para inspecionar uma adoção sem downloads opcionais, execute `sh bootstrap.sh /caminho/do/projeto --sem-download`. Em uma aplicação com CodeGraph já configurado, use `--codegraph-existente`. Para reverter uma atualização já integrada, reverta seu commit em uma branch e confira o projeto com a versão registrada no arquivo `.doc-vibecode/release`.

Os projetos do curso podem usar o MCP do GitHub já autorizado ou a GitHub CLI para issues e PRs. A skill orienta o agente a pesquisar duplicatas, preparar a mudança, vinculá-la à issue e acompanhar os checks. A publicação do aplicativo e o tratamento de permissões continuam sob controle do responsável.
