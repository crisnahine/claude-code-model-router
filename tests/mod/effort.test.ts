// The main conversation's effort between its requests, as the logo tells it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { host } from './host.ts'
import { play } from './play.ts'

const { noteLogo } = await import('../../plugins/model-router/hooks/mod/effort.ts')
const { begin, look, ownEffort } = await import('../../plugins/model-router/hooks/mod/live.ts')

test('the effort that --effort or a saved level set is read off the logo, before a default of the model', async () => {
  const at = async (logo: string | null, model = 'claude-sonnet-5-6'): Promise<string | null> => {
    const [{ $ }, live] = [host(), begin({})]
    $.session.model = async () => model
    if (logo) noteLogo($, live, { model: logo, agent: null, isLive: true })
    return ownEffort(live, (await look($, live)).setup, model)
  }
  assert.deepEqual([await at(null), await at('Sonnet 5.6'), await at('Sonnet 5.6 with high effort'), await at('Opus 5.6 with low effort', 'claude-opus-5-6')], ['medium', 'medium', 'high', 'low'])
})

test('only the logo of the main conversation counts, and one that names no effort takes back the last', () => {
  const [{ $ }, live] = [host({}), begin({})]
  noteLogo($, live, { model: 'Opus 5.6 with xhigh effort', agent: null, isLive: true })
  noteLogo($, live, { model: 'Opus 5.6 with low effort', agent: null, isLive: false })
  noteLogo($, live, { model: 'Opus 5.6 with low effort', agent: 'scout', isLive: true })
  noteLogo($, live, { model: '', agent: null, isLive: true })
  assert.equal(live.logo, 'xhigh')
  noteLogo($, live, { model: 'Opus 5.6', agent: null, isLive: true })
  assert.equal(live.logo, null)
})

test('an effort that the logo names anew holds over a reload of the mod', async () => {
  const session = await play({ isInteractive: true })
  const says = async () => { const { text } = await session.fire('command.run', { command: 'model-router', args: '' }); return / at (\w+) effort/.exec(text)![1] }
  await session.turn(async () => { await session.step({ effort: 'medium' }) }, { text: session.typed('go') })
  // The slider of /effort moved.
  await session.fire('ui.render', { component: 'Welcome', props: { model: 'Opus 5.6 with high effort', agent: null, isLive: true } })
  const before = await says()
  await session.rest()
  await session.reload()
  assert.deepEqual([before, await says()], ['high', 'high'])
})
