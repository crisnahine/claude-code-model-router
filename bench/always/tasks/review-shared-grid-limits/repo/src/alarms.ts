/** Alarms for the control room (OPS-5). */
export class Alarms {
  private readonly write: (line: string) => void;

  constructor(write: (line: string) => void = console.error) {
    this.write = write;
  }

  raise(text: string): void {
    this.write(`ALARM ${text.replace(/\s+/g, " ")}`);
  }
}
