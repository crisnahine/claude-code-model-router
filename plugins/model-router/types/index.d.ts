declare module 'claude-code' {
  interface PluginState {
    'model-router': {
      // What the conversation has on record: its routing switch, what it was told, its agents' runs and what nothing has checked yet
      // (the plugin's own `Book`). It lies in the transcript, so it is checked each time it is read.
      book: object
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
