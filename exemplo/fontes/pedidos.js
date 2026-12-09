export function listarPedidos(client) {
  return client.functions.invoke('listar-pedidos');
}
