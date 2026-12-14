'use strict';

// Emulator smoke: boots Node inside the testnode app and exercises the paths
// mobile builds historically break (sandbox fs, loopback sockets, worker env
// cloning, version metadata).

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const net = require('net');
const { Worker, isMainThread, parentPort } = require('worker_threads');

if (!isMainThread) {
  parentPort.postMessage(process.versions.node);
  return;
}

(async () => {
  // File system round trip inside the app sandbox (filesDir/test is writable).
  const tmp = path.join(__dirname, 'smoke.tmp');
  fs.writeFileSync(tmp, 'ok');
  assert.strictEqual(fs.readFileSync(tmp, 'utf8'), 'ok');
  fs.unlinkSync(tmp);

  // Loopback networking works without any permissions.
  const server = net.createServer((socket) => socket.end('pong'));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  const reply = await new Promise((resolve, reject) => {
    const client = net.connect(port, '127.0.0.1', () => client.write('ping'));
    let data = '';
    client.on('data', (chunk) => { data += chunk; });
    client.on('end', () => resolve(data));
    client.on('error', reject);
  });
  assert.strictEqual(reply, 'pong');
  await new Promise((resolve) => server.close(resolve));

  // Default-env worker: exercises KVStore::Clone (the Android unclonable-env fix).
  const workerNode = await new Promise((resolve, reject) => {
    const worker = new Worker(__filename);
    worker.once('message', resolve);
    worker.once('error', reject);
  });
  assert.strictEqual(workerNode, process.versions.node);

  // Mobile version stamp must track the Node upgrade.
  assert.strictEqual(process.versions.mobile, '24.23.0');

  console.log('SMOKE_OK', process.version, process.versions.mobile);
  process.exit(0);
})().catch((err) => {
  console.error('SMOKE_FAIL', (err && err.stack) || err);
  process.exit(1);
});
