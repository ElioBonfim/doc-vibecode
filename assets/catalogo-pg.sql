-- PostgreSQL 11+. Passe o schema como variável psql: -v schema=public.
\set ON_ERROR_STOP on
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL search_path = pg_catalog;

WITH alvo AS (
  SELECT oid FROM pg_namespace
  WHERE nspname = :'schema' AND has_schema_privilege(oid, 'USAGE')
), tabelas AS (
  SELECT c.oid, c.relname, c.relrowsecurity, c.relforcerowsecurity
  FROM pg_class c JOIN alvo ON alvo.oid = c.relnamespace
  WHERE c.relkind IN ('r', 'p')
), politicas AS (
  SELECT t.relname AS tabela, p.polname AS politica,
    CASE p.polcmd WHEN '*' THEN 'ALL' WHEN 'r' THEN 'SELECT'
      WHEN 'a' THEN 'INSERT' WHEN 'w' THEN 'UPDATE' WHEN 'd' THEN 'DELETE' END AS comando,
    p.polpermissive AS permissiva,
    ARRAY(SELECT CASE WHEN r.id = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(r.id)::text END
          FROM unnest(p.polroles) AS r(id) ORDER BY 1) AS papeis,
    pg_get_expr(p.polqual, p.polrelid) AS expressao_using,
    pg_get_expr(p.polwithcheck, p.polrelid) AS expressao_check
  FROM pg_policy p JOIN tabelas t ON t.oid = p.polrelid
), gatilhos AS (
  SELECT t.relname AS tabela, g.tgname AS gatilho, g.tgenabled AS habilitacao,
    g.tgfoid::regprocedure::text AS rotina, pg_get_triggerdef(g.oid) AS definicao
  FROM pg_trigger g JOIN tabelas t ON t.oid = g.tgrelid WHERE NOT g.tgisinternal
), rotinas AS (
  SELECT p.oid::regprocedure::text AS assinatura, p.prokind AS tipo,
    p.prosecdef AS security_definer, p.provolatile AS volatilidade
  FROM pg_proc p JOIN alvo ON alvo.oid = p.pronamespace
)
SELECT jsonb_pretty(jsonb_build_object(
  'schema', :'schema', 'schema_visivel', EXISTS (SELECT FROM alvo),
  'rls', COALESCE((SELECT jsonb_agg(jsonb_build_object('tabela', relname,
    'habilitada', relrowsecurity, 'forcada', relforcerowsecurity) ORDER BY relname)
    FROM tabelas), '[]'::jsonb),
  'politicas', COALESCE((SELECT jsonb_agg(to_jsonb(p) ORDER BY tabela, politica)
    FROM politicas p), '[]'::jsonb),
  'gatilhos', COALESCE((SELECT jsonb_agg(to_jsonb(g) ORDER BY tabela, gatilho)
    FROM gatilhos g), '[]'::jsonb),
  'rotinas', COALESCE((SELECT jsonb_agg(to_jsonb(r) ORDER BY assinatura)
    FROM rotinas r), '[]'::jsonb)
));
COMMIT;
