CREATE TABLE clientes (
  loja_id integer NOT NULL,
  id bigint NOT NULL,
  nome text NOT NULL,
  PRIMARY KEY (loja_id, id)
);
CREATE TABLE atendentes (id bigint PRIMARY KEY);
CREATE TABLE pedidos (
  id bigint PRIMARY KEY,
  loja_id integer NOT NULL,
  cliente_id bigint NOT NULL,
  atendente_id bigint,
  atualizado_em timestamptz,
  FOREIGN KEY (loja_id, cliente_id) REFERENCES clientes (loja_id, id)
);
CREATE INDEX pedidos_cliente_idx ON pedidos (loja_id, cliente_id);
ALTER TABLE pedidos ENABLE ROW LEVEL SECURITY;
CREATE POLICY escopo_loja ON pedidos FOR SELECT
  USING (loja_id = current_setting('app.loja_id', true)::integer);
CREATE FUNCTION marcar_atualizacao() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.atualizado_em := current_timestamp; RETURN NEW; END;
$$;
CREATE TRIGGER timestamp_pedido BEFORE UPDATE ON pedidos
  FOR EACH ROW EXECUTE FUNCTION marcar_atualizacao();
