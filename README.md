![Doc VibeCode, um guia aberto que se transforma em um mapa do projeto](assets/capa-doc-vibecode.png)

# Doc VibeCode

Recebeu um projeto do curso e quer saber por onde começar? O Doc VibeCode pede à sua IA que prepare um guia da pasta que você abriu. Você poderá perguntar onde fica uma função, quais tabelas ela usa e como testar uma mudança. O guia e o mapa ficam no seu computador.

## Como usar

1. Abra **a pasta do projeto que você recebeu** no Codex ou no Claude Code.
2. Copie toda a mensagem abaixo e cole no chat desse projeto.
3. Quando a IA terminar, abra o guia ou o mapa pelo caminho que ela mostrar.

```text
Prepare o projeto aberto com o Doc VibeCode de https://github.com/ElioBonfim/doc-vibecode. A skill está em https://github.com/ElioBonfim/doc-vibecode/blob/v0.1.0/skills/doc-vibecode/SKILL.md.

Guarde o caminho da pasta atual como destino. Use a versão registrada em .doc-vibecode/release se esse arquivo existir, ou v0.1.0 no primeiro uso. Procure a cópia dessa versão em ${XDG_DATA_HOME:-$HOME/.local/share}/doc-vibecode/versions/VERSAO, substituindo VERSAO pela tag. Se faltar, crie a pasta pai e clone ali o repositório oficial com git clone --depth 1 --branch TAG, usando a tag e o caminho resolvidos. Se já existir, confira a origem e a versão e reutilize a cópia.

Execute o bootstrap.sh dessa cópia com sh, passando o caminho absoluto do meu projeto como primeiro argumento. Se já houver um MCP CodeGraph configurado para este projeto, preserve-o com --codegraph-existente. Leia a skill da versão instalada e siga suas instruções. Gere o guia, configure os hooks e confira o mapa. Use apenas as configurações locais do projeto e mantenha senhas e tokens fora da conversa.

Ao terminar, mostre onde abrir o guia e o mapa e sugira uma primeira pergunta sobre meu projeto. Se faltar um acesso, explique como configurá-lo em passos simples.
```

**Vai abrir outro projeto?** Cole a mesma mensagem na nova pasta. O computador reaproveita as ferramentas já preparadas. Cada projeto tem suas próprias instruções, conexões, lições e mapa. Se repetir o pedido na mesma pasta, o instalador confere a configuração existente.

**Quer ver um exemplo primeiro?** [Baixe o mapa de uma loja fictícia](https://github.com/ElioBonfim/doc-vibecode/releases/download/v0.1.0/doc-vibecode-demonstracao.zip), descompacte a pasta e abra `docs/site/index.html`.

## O que você vai encontrar

| O que você quer fazer | Onde começar |
| --- | --- |
| Entender o projeto | Abra `docs/README.md`. A IA pode completar o guia com os comandos para iniciar e testar a aplicação. |
| Explorar o mapa | Abra `docs/site/index.html` com dois cliques. Pesquise uma tabela ou coluna e clique em uma ficha para ver os detalhes e as relações disponíveis. |
| Entender o que acontece ao clicar em uma tela | Peça à IA para registrar a jornada em `docs/fluxos/`, com os arquivos que sustentam cada etapa. |
| Lembrar como um erro foi corrigido | Consulte `docs/licoes/`. Peça à IA para anotar a causa, a correção e como testar se o erro voltou. |
| Entregar uma melhoria aos colegas | Peça para conferir a documentação, explicar o que mudou e preparar uma proposta de alteração no GitHub. |

### Três pedidos para experimentar

- “Mostre os três arquivos que eu deveria ler primeiro e me explique para que servem.”
- “Quando alguém consulta um pedido, de onde vêm os dados? Mostre a evidência e diga o que ainda falta confirmar.”
- “Atualize o mapa depois da minha mudança e confira se o guia continua correto.”

### Qual mapa escolher?

**Essencial** é o padrão. Abre no navegador e funciona sem internet. **Guiado** aceita diagramas com etapas que a IA prepara para explicar um fluxo. Se preferir ler apenas os textos, peça **somente Markdown**. Você pode mudar de ideia e gerar o HTML a partir do último catálogo salvo.

### E se o projeto tiver banco de dados?

O kit reconhece arquivos Prisma, migrations e funções locais do Supabase. Para confirmar tabelas, chaves, índices e políticas que existem no PostgreSQL, ele precisa de um acesso de leitura do ambiente de desenvolvimento. A IA pode aproveitar a configuração local e dizer exatamente o que falta. **Nunca cole senhas no chat.** O guia distingue o que foi encontrado no código daquilo que foi confirmado no banco.

### Preciso instalar algo antes?

Abra o projeto em um agente com acesso à pasta e ao terminal. Na primeira vez, ele usa Git e internet para baixar o kit. O instalador prepara o ambiente Python e as ferramentas compatíveis em macOS, Linux ou Windows com WSL2. O modo guiado com Archify também precisa de Node. Se o projeto veio em ZIP e ainda não usa Git, o guia e o mapa funcionam; a IA indica quando poderá ativar a verificação de commits.

[Detalhes de instalação, banco e atualização](docs/operacao/do-kit.md) · [Exemplo de uma jornada](exemplo/fontes/fluxo.json) · [Planejamento do produto](docs/planejamento/PRD-doc-vibecode.md)
