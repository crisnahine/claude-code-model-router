export const log = {
  info: (text) => process.stdout.write(`${text}\n`),
  error: (text, error) => process.stderr.write(`${text}: ${error?.stack ?? error}\n`),
};
