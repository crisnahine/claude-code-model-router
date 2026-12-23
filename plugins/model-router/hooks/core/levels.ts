// Levels and efforts: how much reasoning a call needs, and the steps between them.
export const LEVELS = ['lookup', 'standard', 'complex', 'hardest', 'frontier'] as const
export type Level = (typeof LEVELS)[number]
export type LevelSpec = { needs: number; effort: string | null }

export const EFFORTS: readonly string[] = ['low', 'medium', 'high', 'xhigh', 'max']
export const DEFAULT_EFFORT = 'medium'

export const rank = (level: Level): number => LEVELS.indexOf(level)
export const parseLevel = (value: unknown): Level | null => LEVELS.find(level => level === value) ?? null

export const isEffort = (value: unknown): value is string => typeof value === 'string' && EFFORTS.includes(value)
export const step = (effort: string): number => EFFORTS.indexOf(effort)

export function above(effort: string | null | undefined, than: string | null | undefined): boolean {
  return isEffort(effort) && isEffort(than) && step(effort) > step(than)
}

export const oneStep = (effort: string | null): string | null =>
  isEffort(effort) ? EFFORTS[Math.min(step(effort) + 1, EFFORTS.length - 1)]! : null

/** A stronger model starts one effort level below the run it takes over from, and never below medium. */
export const below = (effort: string): string => EFFORTS[Math.max(step(effort) - 1, step('medium'))]!

export const lowest = (efforts: readonly string[]): string => efforts.reduce((a, b) => (step(b) < step(a) ? b : a))
export const highest = (efforts: readonly string[]): string => efforts.reduce((a, b) => (step(b) > step(a) ? b : a))

/** An effort held to the maxEffortLevel cap, and the reason to add when it was. Under a managed lockedEffortLevel every
 *  request runs at that level, which the cap still holds. */
export function capped(effort: string | null, cap: string | null | undefined, lock: string | null = null): [string | null, string] {
  if (isEffort(lock) && isEffort(effort)) {
    const level = capped(lock, cap)[0]
    return level === effort ? [effort, ''] : [level, `; effort set to ${level} by lockedEffortLevel`]
  }
  if (isEffort(effort) && isEffort(cap) && step(effort) > step(cap)) return [cap, `; effort held to ${cap} by maxEffortLevel`]
  return [effort, '']
}
