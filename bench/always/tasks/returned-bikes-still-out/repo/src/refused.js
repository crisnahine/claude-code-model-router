// What a command throws when it can't be done. Nothing has changed then.
export class Refused extends Error {
  name = 'Refused';
}
