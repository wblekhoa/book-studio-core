// Read-only presentation adapter. All approvals and corrections remain chat instructions.
let current = null
let active = null
let refreshing = null
let unavailable = false
let revision = 0

// Icon-first, English: one glyph + one word per stage; a sentence only when the reader must reply.
// Glyphs from the WGL4 set (in Consolas, Cascadia and every default Windows console font); words match the
// review page and the panel (src/bookstudio/icons.py STAGE_VIEW).
const STAGES = { pilot_proposed: ['○', 'Sample proposed', true], pilot_active: ['►', 'Sample', false],
  pilot_review_required: ['●', 'Sample ready', true], full_active: ['►', 'Translating', false],
  finished: ['√', 'Done', false], legacy: ['►', 'Expert project', false] }
const meter = (done, total) => { const n = total ? Math.round(6 * done / total) : 0; return '█'.repeat(n) + '░'.repeat(6 - n) }

// Claude Code hands a hook an MCP result as JSON text; `$.mcp.call` returns the SDK object.
function parse(text) { try { return JSON.parse(text) } catch { return null } }
function snapshot(result) {
  if (result?.isError) return null
  let payload = typeof result === 'string' ? parse(result) : result?.structuredContent ?? result
  if (!payload?.view && Array.isArray(result?.content)) {
    const block = result.content.find(item => item?.type === 'text' && typeof item.text === 'string')
    payload = block ? parse(block.text) : payload
  }
  return payload?.status === 'pass' && payload.view?.coverage ? payload.view : null
}

async function refresh($) {
  if (!active || refreshing === active || current?.stage === 'finished') return
  const selection = active
  const version = revision
  refreshing = selection
  try {
    const result = await $.mcp.call(selection.server, 'view', { project: selection.project })
    if (active !== selection || revision !== version) return
    const view = snapshot(result)
    if (view) { current = view; unavailable = false } else unavailable = true
  } catch { if (active === selection && revision === version) unavailable = true }
  finally { if (refreshing === selection) refreshing = null; $.ui.invalidate('ui.render') }
}

export function register(on) {
  on('session.start', async ($, e, next) => {
    $.clock.every(6000, async () => { await refresh($) })
    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    if (!/^mcp__.*book[_-]studio.*__(view|review|status|start|pilot|apply_response|apply_drafts|finish|verify)$/.test(e.tool) || typeof e.project !== 'string') return next(e)
    const server = e.tool.slice(5, e.tool.lastIndexOf('__'))
    if (!active || active.server !== server || active.project !== e.project) {
      active = { server, project: e.project }; current = null; unavailable = false
      $.ui.invalidate('ui.render')
    }
    const selection = active
    const version = ++revision
    const result = await next(e)
    if (active !== selection || revision !== version) return result
    const view = snapshot(result?.result)
    if (view) { current = view; unavailable = false; $.ui.invalidate('ui.render') }
    else await refresh($)
    return result
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const original = await next(e)
    if (!current) return original
    const { Box, Text } = $.ui.resolve(e)
    const c = current.coverage
    const [glyph, word, waiting] = STAGES[current.stage] || STAGES.legacy
    return Box({ flexDirection: 'column', children: [original,
      Text({ children: [`Book Studio · ${current.title || current.project}  ${meter(c.translated, c.eligible)} ${c.translated}/${c.eligible}`], dimColor: true }),
      Text({ children: [unavailable ? '! Updates unavailable · ask in chat' : `${glyph} ${word}${waiting ? ' · Reply in chat' : ''}`] })
    ] })
  })
}
