---
name: doc-vibecode
description: Prepara e mantém o guia de continuidade de um projeto, seus mapas de código e banco, jornadas, lições e histórico Git. Use no primeiro contato com um projeto ou para atualizar e consultar sua documentação.
---

# Doc VibeCode

Use a pasta aberta pelo aluno como destino. A entrada oficial de instalação está no README de https://github.com/ElioBonfim/doc-vibecode. Para um projeto preparado, execute `.doc-vibecode/doc` a partir da raiz com um dos comandos abaixo.

## Preparar e explicar

1. Leia as instruções locais, o estado do Git e o índice em `docs/README.md`. Reconheça scripts e testes efetivamente disponíveis. Documente em `docs/operacao/README.md` como executar o projeto a partir de um clone limpo. Não execute rotinas de publicação da aplicação durante a documentação.
2. Execute `doctor` e consulte as pendências. O resolvedor local usa as chaves permitidas dos arquivos de ambiente do serviço. Deixe valores fora da conversa. Mostre ao aluno o nome do campo que falta, para qual serviço serve e como testar novamente. Use o ambiente de desenvolvimento. Para outro host, confirme identidade e escopo antes de configurar `host_autorizado`.
3. Execute `sync` e `check`. Localize os principais módulos em `docs/gerado/guia.md`. Use `find "termo"` para recuperar a ficha, os consumidores e as lições relevantes. Com MCP CodeGraph, teste uma consulta de símbolo do próprio checkout. Caso o projeto já use outro provedor CodeGraph, preserve-o com a opção de instalação `--codegraph-existente`.
4. Complete os documentos curados com observações do projeto. Em cada jornada relevante cite papel, gatilho, tela, função, acesso aos dados, resultado, falha e uma fonte verificável. Identifique explicitamente o que foi lido em código, o que foi testado e o que é hipótese. Para apresentar uma jornada curada no mapa, crie `docs/fluxos/nome.json` com `{"nome":"Consultar pedidos","etapas":["Abrir a tela — web/pedidos.ts","Consultar a função — api/pedidos.ts"]}`, substituindo o exemplo por evidências reais.
5. Abra `docs/site/index.html` e teste uma ficha e uma jornada. O aluno pode pedir HTML essencial, guiado ou somente Markdown. Execute `html --modo essencial|guiado|nenhum` com uma dessas opções. No modo guiado, crie um modelo Archify em `docs/fluxos/modelos/` e valide sua entrega. Informe os caminhos e as lacunas concretas.

## Dados e cobertura

O inventário encontra migrations, modelos Prisma comuns e Edge Functions locais. Uma relação declarada pelo ORM exige confirmação no catálogo para ser chamada de FK física. Respeite nomes mapeados, FKs compostas, RLS, gatilhos, views e rotinas sobrecarregadas. Inspecione construções do ORM que o leitor simplificado não reconheça. Use tabelas qualificadas por serviço e schema. Desenvolva perfis separados em monorepos com conexões diferentes.

Para conferir uma implantação Supabase, use o projeto exato autorizado e a sessão oficial da CLI. Compare o resultado de `supabase functions list --project-ref REF` com os entrypoints configurados. Guarde apenas nome, estado, referência da fonte e momento da observação em `docs/operacao/`. Para afirmar execução da função, cite teste ou trace. Arquivos, includes dinâmicos e workers devem ser revisados quando mudarem o mapa.

## Manter e entregar

- Mudou o código ou uma migration? Atualize as jornadas e rode `sync` e `check`. Registre o que uma verificação real demonstrou.
- Corrigiu uma regressão? Registre em `docs/licoes/` sintoma, causa comprovada, correção, teste preventivo e issue/PR. Use `docs/decisoes/` para decisões com alternativa considerada e motivo.
- Preserve a organização do projeto. Mostre exemplos próximos de onde implementar e testar uma mudança. Proponha movimentações de arquivos separadamente.
- Para um problema acompanhável, pesquise issues abertas e encerradas no GitHub daquele projeto. Com autorização de escrita, reutilize a issue certa ou crie uma com o resultado esperado e o observado. Após timeout, verifique antes de repetir.
- Integre pela branch de trabalho e pelo PR. Revise o staging com o usuário, testes, docs e a branch de destino. Use `Closes #N` para correção completa na branch padrão. Use títulos feat, improve, fix, perf, security, docs ou chore. `history` mostra o histórico. `history --gravar` prepara o changelog para a revisão de uma release.
- No primeiro diagnóstico da semana, consulte `update` se houver rede. Em caso de erro, informe que a versão remota é desconhecida. Somente aplique uma atualização solicitada com `update --apply`; revise conflitos na branch local. Push, merge, publicação, mudança de visibilidade e operações de produção obedecem à autorização do usuário.
