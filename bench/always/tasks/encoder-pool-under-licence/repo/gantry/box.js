import { connect } from 'node:net';
import { once } from 'node:events';

/**
 * Speaks to the encoder box: a connection for each session. We send a line of JSON and then `size` bytes, and get the same back:
 * `{ "ok": true, "size": 4180 }`, or `{ "ok": false, "error": "busy" }`.
 */
export class Box {
  constructor({ address, port }) {
    this.address = address;
    this.port = port;
  }

  async open() {
    const socket = connect(this.port, this.address);
    await once(socket, 'connect');
    const session = new Session(socket);
    await session.ask({ do: 'open' });
    return session;
  }
}

class Session {
  #socket;
  #reader;
  #left = Buffer.alloc(0);

  constructor(socket) {
    this.#socket = socket;
    this.#reader = socket[Symbol.asyncIterator]();
    socket.on('error', () => {});
  }

  async #more() {
    const { value, done } = await this.#reader.next();
    if (done) throw new Error('the box has hung up');
    this.#left = Buffer.concat([this.#left, value]);
  }

  async #bytes(size) {
    while (this.#left.length < size) await this.#more();
    const bytes = this.#left.subarray(0, size);
    this.#left = this.#left.subarray(size);
    return bytes;
  }

  async ask(message, bytes = Buffer.alloc(0)) {
    this.#socket.write(`${JSON.stringify({ ...message, size: bytes.length })}\n`);
    this.#socket.write(bytes);
    while (!this.#left.includes(10)) await this.#more();
    const answer = JSON.parse((await this.#bytes(this.#left.indexOf(10) + 1)).toString());
    if (!answer.ok) throw new Error(`the box says: ${answer.error}`);
    return this.#bytes(answer.size ?? 0);
  }

  encode(bytes, format) {
    return this.ask({ do: 'encode', format }, bytes);
  }

  async check() {
    await this.ask({ do: 'check' });
    return true;
  }

  async close() {
    try {
      await this.ask({ do: 'close' });
    } finally {
      this.#socket.destroy();
    }
  }
}
