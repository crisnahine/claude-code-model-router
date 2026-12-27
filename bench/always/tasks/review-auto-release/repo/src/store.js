const copy = (value) => (value === undefined ? null : structuredClone(value));

/**
 * Keeps everything, in memory for now. What it hands out are copies, so a change is kept only by `save`.
 *
 * A sample has `id`, `patient`, `ward`, `tests` and `receivedAt`. A result has `id`, `sample`, `patient`, `ward`, `test`, `analyser`, `value`, `flag`,
 * `status`, `reason`, `receivedAt`, `releasedAt`, `releasedBy` and `history`.
 */
export class Store {
  #samples = new Map();
  #results = new Map();
  #controls = [];
  #calls = [];
  #notices = [];
  #queue = [];
  #settings = { autoRelease: false };
  #last = Promise.resolve();

  /** Do `job` while no other transaction runs. When it throws, everything is as it was before. */
  transaction(job) {
    const turn = this.#last.then(async () => {
      const before = structuredClone([this.#samples, this.#results, this.#controls, this.#calls, this.#notices, this.#queue, this.#settings]);
      try {
        return await job();
      } catch (error) {
        [this.#samples, this.#results, this.#controls, this.#calls, this.#notices, this.#queue, this.#settings] = before;
        throw error;
      }
    });
    this.#last = turn.catch(() => {});
    return turn;
  }

  async addSample(sample) {
    this.#samples.set(sample.id, copy(sample));
  }

  async sample(id) {
    return copy(this.#samples.get(id));
  }

  /** Store a new result and return it with its id. */
  async addResult(result) {
    const id = this.#results.size + 1;
    this.#results.set(id, copy({ ...result, id }));
    return this.result(id);
  }

  async result(id) {
    return copy(this.#results.get(id));
  }

  async save(result) {
    this.#results.set(result.id, copy(result));
  }

  /** All results, in the order in which they came in. */
  async results(wanted = () => true) {
    return [...this.#results.values()].filter(wanted).map(copy);
  }

  async resultsOfSample(sample) {
    return this.results((result) => result.sample === sample);
  }

  /** What a patient had of one test, the newest first. */
  async history(patient, test) {
    const found = await this.results((result) => result.patient === patient && result.test === test);
    return found.reverse();
  }

  async addControl(control) {
    this.#controls.push(copy(control));
  }

  /** The last control of a test on an analyser, or null. */
  async lastControl(analyser, test) {
    return copy(this.#controls.findLast((control) => control.analyser === analyser && control.test === test));
  }

  async addCall(call) {
    this.#calls.push(copy(call));
  }

  async calls() {
    return copy(this.#calls);
  }

  /** What the ward's own system is told. */
  async addNotice(notice) {
    this.#notices.push(copy(notice));
  }

  async notices() {
    return copy(this.#notices);
  }

  /** Put a sample at the end of the queue for automatic release. */
  async enqueue(sample) {
    this.#queue.push(sample);
  }

  async queueLength() {
    return this.#queue.length;
  }

  /** Take up to `most` samples off the queue, those that have waited longest first. */
  async takeFromQueue(most) {
    return this.#queue.splice(0, most);
  }

  async settings() {
    return copy(this.#settings);
  }

  async change(settings) {
    Object.assign(this.#settings, settings);
  }
}
