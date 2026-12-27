import { randomUUID } from "node:crypto";
import { connect } from "node:net";

const LINE_END = "\r\n";

/** Hands mails to the mail server of the office, one connection for each mail. */
export class Mailer {
  constructor({ host, port, from }) {
    Object.assign(this, { host, port, from });
  }

  /** Resolves when the server has accepted the mail, and rejects when it refuses it or can't be reached. */
  async send({ to, subject, text }) {
    const socket = connect(this.port, this.host);
    socket.setEncoding("utf8").setTimeout(20_000, () => socket.destroy(new Error("the mail server doesn't answer")));
    const answers = socket[Symbol.asyncIterator]();
    const say = async (line, wanted) => {
      if (line !== null) socket.write(line + LINE_END);
      const { value = "", done } = await answers.next();
      if (done || !value.startsWith(wanted)) throw new Error(`the mail server said: ${value.trim() || "nothing"}`);
    };
    try {
      await say(null, "220");
      await say("HELO storeroom", "250");
      await say(`MAIL FROM:<${this.from}>`, "250");
      await say(`RCPT TO:<${to}>`, "250");
      await say("DATA", "354");
      const head = [`From: ${this.from}`, `To: ${to}`, `Subject: ${subject}`, `Message-ID: <${randomUUID()}@storeroom>`];
      const body = text.split("\n").map((line) => (line.startsWith(".") ? `.${line}` : line));
      await say([...head, "Content-Type: text/plain; charset=utf-8", "", ...body, "."].join(LINE_END), "250");
    } finally {
      socket.end();
    }
  }
}
