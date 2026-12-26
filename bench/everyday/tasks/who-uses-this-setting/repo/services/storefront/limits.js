"use strict";

// Numbers that the pages need. The operating systems of our customers show sizes in steps of 1000, so the shop does too.
const MB = 1000 * 1000;

function warnAbove(env = process.env) {
  const mb = Number(env.MAX_PHOTO_MB || 50);
  if (!Number.isFinite(mb) || mb <= 0) throw new Error(`MAX_PHOTO_MB is ${env.MAX_PHOTO_MB}`);
  return Math.floor(mb * MB);
}

function readable(bytes, language) {
  const number = new Intl.NumberFormat(language, { maximumFractionDigits: 1 });
  return bytes < MB ? `${number.format(bytes / 1000)} kB` : `${number.format(bytes / MB)} MB`;
}

module.exports = { warnAbove, readable };
