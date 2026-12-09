export function lerPedidos(db) {
  return db.from('pedidos').select('id, cliente_id');
}
