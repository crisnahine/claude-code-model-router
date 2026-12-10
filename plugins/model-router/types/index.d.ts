declare module 'claude-code' {
  type ModelRouterWant = { effort: 'low' | 'medium' | 'high' | 'xhigh' | 'max'; raiseOnly: boolean }

  interface PluginState {
    'model-router': {
      // What a reload of the mod keeps for the session it names: each map is a list of [key, value] pairs, oldest first.
      book: {
        session: string
        agentEffort: [string, ModelRouterWant][]
        inFlight: [string, (ModelRouterWant | null)[]][]
        notes: [string, string][]
        callerEffort: [string, 'low' | 'medium' | 'high' | 'xhigh' | 'max'][]
        marked: [string, boolean][]
        confirm?: { id: string; kind: 'given'; session_id?: string; table?: true; model?: string; whole?: true }
      }
      // Where each of the session's newest Agent calls went, by tool_use_id, for the line under the call and the pane.
      routes: {
        cap?: string
        floor?: string
        session?: { model: string; effort?: string }
        plain?: true
        routes: Record<string, { model?: string; was?: string; effort?: string; level?: string }>
      }
      // The session's agents and its delegation count, as the open pane last read them.
      board: {
        model?: string
        routing?: boolean
        delegation?: { strict: boolean; moved: number; bar?: number; lifted: boolean }
        agents: {
          id: string
          name: string
          status: string
          call?: string
          model?: string
          effort?: string
          usd?: number
          unpriced?: true
          tokens?: { model: string; input: number; output: number; cache_read: number; cache_write: number; cache_write_1h?: number }[]
        }[]
      }
    }
  }
}
