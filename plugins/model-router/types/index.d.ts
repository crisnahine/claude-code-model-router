declare module 'claude-code' {
  interface PluginState {
    'model-router': {
      // What the conversation has on record: its routing switch, what it was told, its agents' runs and what nothing has checked yet
      // (the plugin's own `Book`). It lies in the transcript, so it is checked each time it is read.
      book: object
      // What the drawings say of the routing: its limits, the models it picks from, and where the newest Agent calls went, by tool_use_id.
      routes: {
        cap?: string
        floor?: string
        ignored?: string // a minimum above the limit, which doesn't hold
        session?: { model: string; effort?: string }
        plain?: true
        colorless?: true // NO_COLOR is set, so Claude Code draws a terminal without color
        still?: true // Claude Code's own setting asks for less motion, which a picture in an app doesn't hear of
        // The models from the weakest up, with the work each one gets, or why it gets none.
        rungs?: { name: string; work?: string; out?: string; retry?: true }[]
        // `why` is a few plain words, and `reason` the router's own. The rest is known once the agent has run.
        routes: Record<string, { model?: string; was?: string; effort?: string; why?: string; reason?: string; ran?: string; ms?: number; usd?: number; unpriced?: true }>
      }
      // The session's agents, as they were last read.
      board: {
        load?: number // when the load of the mod began that wrote it
        model?: string // the session's own
        on?: string // what its conversation runs on in place of that
        routing?: boolean
        blocked?: string // why no agent can start, while none can
        now?: number // while an agent works, for how long it has
        agents: {
          id: string
          name: string
          type?: string
          doing?: string // the agent's own latest word on its work
          status: string
          call?: string
          model?: string
          effort?: string
          usd?: number
          unpriced?: true
          earlier?: { usd?: number; unpriced?: true } // what it had cost at the last clear, which `usd` takes in
          tokens?: number
          started?: number
          ms?: number // how long its runs took
          runs?: number // how many, where a message woke it
          rests?: [from: number, to: number][] // when it was idle between them. `started` is later than its first start by that long
        }[]
        // The agents that ended before those, by the hour they ended in, what they ran on and how they ended.
        past?: { at?: number; status: string; model?: string; count: number; usd: number; isOpen?: true }[]
        old?: string[] // the agents of cleared conversations that Claude Code still lists
      }
      // The agents behind the board's `past`, each with the row it had, what it added there and where its call went. The pane lists those of an
      // hour that the person opens, and a message can wake one, also after the mod was loaded again.
      gone: {
        row: PluginState['model-router']['board']['agents'][number]
        past: NonNullable<PluginState['model-router']['board']['past']>[number]
        route?: PluginState['model-router']['routes']['routes'][string]
      }[]
      // What each agent had used as it was last counted, by its id.
      counted: Record<string, { tokens: Readonly<Record<string, number>>; usd: number | null; noPrice: boolean; plan: boolean }>
      // The type of each workflow's agent, by its id, and of each agent that went on across a clear.
      types: Record<string, string>
      // What Claude Code tells of the session only once, such as the model a resume put it on beside the person's own. `isMate`: a teammate in a pane.
      // `advisor`: the project's that a terminal started with, null for none. `isFreed`: the person gave the choice of the model back.
      // `ids`: the version that each model's name ran on here, as the answers told. `pick`: the effort of the last prompt that no skill set one for, and whether
      // the person chose it. `isGiven`: they gave it back, and the rows can hold an older level.
      session: { resumed?: { on: string; own?: string }; own?: string | null; pick?: { model?: string; effort?: string | null; isTheirs: boolean; isGiven?: boolean; before?: string }; logo?: string | null; typed?: string | null; flagged?: unknown; isFreed?: boolean; isMate?: boolean; advisor?: string | null; ids?: Record<string, string> }
      // The notices that the person has read in this session, which a reload of the mod would show again.
      noticed: { lines: string[] }
      // What CLAUDE_CODE_WEB_SEARCH_MODEL said before an agent's search was held, null where it was unset, and what the mod set it to until the search is over.
      search: { was: string | null; set: string } | null
      // The agent and the group of earlier ones that the person opened in the pane, and the failed and stopped ones they have seen.
      unfolded: { id: string | null; group?: string | null; seen?: string[] }
      // Whether the person closed the pane in this window.
      closed: { isClosed: boolean }
      // The look of the pane that the person chose in this session, over which values of the option, and whether it could not be saved there.
      look: { on: string; over: string[]; isHeld?: true }
    }
  }
}
