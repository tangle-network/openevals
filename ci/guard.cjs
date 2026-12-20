const net = require('node:net')
const peer = new URL(process.env.OPENEVALS_FIXTURE)
if (peer.hostname !== '127.0.0.1' || !peer.port || peer.protocol !== 'http:'
    || process.env.OPENAI_BASE_URL !== peer.href || process.env.OPENAI_API_KEY !== 'synthetic-only') {
  throw new Error('Only the disposable fixture is allowed')
}
process.syntheticGuard = true
const connect = net.Socket.prototype.connect
net.Socket.prototype.connect = function (...args) {
  const params = Array.isArray(args[0]) ? args[0] : args
  const options = typeof params[0] === 'object' ? params[0] : {port: params[0], host: params[1]}
  // The test runner and language servers also use local Unix pipes.
  if (!options.path && (options.host !== peer.hostname || String(options.port) !== peer.port)) {
    throw new Error('Outbound sockets are disabled during synthetic evaluation')
  }
  return connect.apply(this, args)
}
