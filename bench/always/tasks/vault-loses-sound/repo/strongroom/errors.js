/** Something that the person at the keyboard can do something about. The command ends with 1 and its message. */
export class Refusal extends Error {}

/** The command line itself is wrong. The command ends with 2 and its message. */
export class Usage extends Error {}
