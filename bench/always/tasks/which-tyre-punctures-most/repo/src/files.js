import { readCsv } from './csv.js';

const data = (name) => new URL(`../data/${name}`, import.meta.url);

export const readBikes = () => readCsv(data('bikes.csv'));

export const readTyres = () => readCsv(data('tyres.csv'));

export const readHires = () =>
  readCsv(data('hires.csv')).map((one) => ({ ...one, hire: Number(one.hire), km_out: Number(one.km_out), km_back: Number(one.km_back) }));

export const readWorkshop = () =>
  readCsv(data('workshop.csv')).map((one) => ({ ...one, entry: Number(one.entry), km: Number(one.km), corrects: one.corrects && Number(one.corrects) }));
