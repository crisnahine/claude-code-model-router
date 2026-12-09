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
    }
  }
}
