import { appendFileSync } from 'node:fs';
import { join } from 'node:path';

/** One line for each command that changed the vault. Nothing reads it but people. */
export function note(vault, words) {
  appendFileSync(join(vault.folder, 'journal.log'), `${vault.day} ${words.join(' ')}\n`);
}
