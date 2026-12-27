import { Refusal, Usage } from './errors.js';

/** Raw sound: 8,000 samples a second, one byte each. */
export const RATE = 8_000;

/** Seconds from the command line, with up to three decimals, as a number of samples. */
export function samples(text) {
  if (!/^\d+(\.\d{1,3})?$/.test(text)) throw new Usage(`${text} is no time in seconds`);
  return Math.round(Number(text) * RATE);
}

export function seconds(count) {
  return (count / RATE).toFixed(3);
}

function within(sound, from, to) {
  if (from >= to) throw new Refusal('the part would be empty');
  if (to > sound.length) throw new Refusal(`the sound ends at ${seconds(sound.length)}`);
}

export function keep(sound, from, to) {
  within(sound, from, to);
  return sound.subarray(from, to);
}

export function takeOut(sound, from, to) {
  within(sound, from, to);
  if (to - from === sound.length) throw new Refusal('nothing would be left');
  return Buffer.concat([sound.subarray(0, from), sound.subarray(to)]);
}

export function putIn(sound, other, at) {
  if (at > sound.length) throw new Refusal(`the sound ends at ${seconds(sound.length)}`);
  return Buffer.concat([sound.subarray(0, at), other, sound.subarray(at)]);
}
