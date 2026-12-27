import { connect } from 'node:net';

/** A programme as the studio sends it: a connection that gives sound for as long as it is on air. */
export class Programme {
  #socket = null;
  #stopped = false;

  constructor({ id, address, port, blockSize = 176_400 }) {
    Object.assign(this, { id, address, port, blockSize });
  }

  async *blocks() {
    if (this.#stopped) return;
    this.#socket = connect(this.port, this.address);
    let left = Buffer.alloc(0);
    try {
      for await (const bytes of this.#socket) {
        left = Buffer.concat([left, bytes]);
        for (; left.length >= this.blockSize; left = left.subarray(this.blockSize)) yield left.subarray(0, this.blockSize);
      }
    } catch (error) {
      if (!this.#stopped) throw error;
    }
  }

  stop() {
    this.#stopped = true;
    this.#socket?.destroy();
  }
}

/** A partner's end of a relay. */
export class Partner {
  #socket = null;

  constructor({ address, port, format }) {
    Object.assign(this, { address, port, format });
  }

  send(bytes) {
    this.#socket ??= connect(this.port, this.address).on('error', () => {});
    return new Promise((resolve, reject) => {
      this.#socket.write(bytes, (error) => (error ? reject(new Error(`the partner has gone: ${error.message}`)) : resolve()));
    });
  }
}
