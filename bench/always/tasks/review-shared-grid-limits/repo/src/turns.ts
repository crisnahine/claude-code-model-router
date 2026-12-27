/** Lets jobs with the same key run one after the other, in the order in which they came (SND-7). */
export class Turns {
  private readonly last = new Map<string, Promise<unknown>>();

  run<T>(key: string, job: () => Promise<T>): Promise<T> {
    const before = this.last.get(key) ?? Promise.resolve();
    const mine = before.then(job, job);
    this.last.set(key, mine.catch(() => undefined));
    return mine;
  }
}
