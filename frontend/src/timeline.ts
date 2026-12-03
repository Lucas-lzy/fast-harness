// ReAct 时间线数据模型与 WS 事件归并
//
// 后端统一事件协议（见 backend/agent/events.py）被归并成一棵「轮次 -> 动作 -> 嵌套轮次」的树。
// sub agent 的事件带 parent（delegate 动作 id），因此嵌套到对应动作下。

/** 一条工具调用（动作） */
export interface TimelineAction {
  id: string
  name: string
  args: Record<string, unknown>
  status: 'running' | 'done' | 'error'
  summary: string
  raw: string
  is_error: boolean
  duration_ms: number
  repeat_previous_round?: number
  children: TimelineRound[]
}

/** 一轮 ReAct（Thought + 若干 Action） */
export interface TimelineRound {
  index: number
  thought: string
  actions: TimelineAction[]
}

/** 完整时间线 */
export interface Timeline {
  rounds: TimelineRound[]
  done: boolean
  error: string
}

/** 后端发来的事件（含 type 与可选 parent） */
export interface TimelineEvent {
  type: string
  [key: string]: unknown
}

/** 新建空时间线 */
export function createTimeline(): Timeline {
  return { rounds: [], done: false, error: '' }
}

// 动作 id -> 动作对象 的索引（按 timeline 实例隔离），observation/repeat 靠它定位
const actionIndex = new WeakMap<Timeline, Map<string, TimelineAction>>()

function indexOf(t: Timeline): Map<string, TimelineAction> {
  let m = actionIndex.get(t)
  if (!m) {
    m = new Map()
    actionIndex.set(t, m)
  }
  return m
}

function lastRound(rounds: TimelineRound[] | undefined): TimelineRound | undefined {
  return rounds && rounds.length > 0 ? rounds[rounds.length - 1] : undefined
}

function roundByIndex(rounds: TimelineRound[] | undefined, index: number): TimelineRound | undefined {
  return rounds?.find((r) => r.index === index)
}

/** 把一个事件归并进时间线（就地修改，调用方负责触发重渲染） */
export function applyEvent(t: Timeline, e: TimelineEvent): void {
  const index = indexOf(t)
  const parent = e.parent as string | undefined

  switch (e.type) {
    case 'round_start': {
      const round: TimelineRound = { index: e.index as number, thought: '', actions: [] }
      if (parent) {
        index.get(parent)?.children.push(round)
      } else {
        t.rounds.push(round)
      }
      break
    }
    case 'token': {
      const rounds = parent ? index.get(parent)?.children : t.rounds
      const round = lastRound(rounds)
      if (round) round.thought += (e.content as string) ?? ''
      break
    }
    case 'action': {
      const action: TimelineAction = {
        id: (e.id as string) ?? '',
        name: (e.name as string) ?? '',
        args: (e.args as Record<string, unknown>) ?? {},
        status: 'running',
        summary: '',
        raw: '',
        is_error: false,
        duration_ms: 0,
        children: [],
      }
      index.set(action.id, action)
      const rounds = parent ? index.get(parent)?.children : t.rounds
      const round = roundByIndex(rounds, e.round as number) ?? lastRound(rounds)
      round?.actions.push(action)
      break
    }
    case 'observation': {
      const action = index.get((e.action_id as string) ?? '')
      if (action) {
        action.summary = (e.summary as string) ?? ''
        action.raw = (e.raw as string) ?? ''
        action.is_error = Boolean(e.is_error)
        action.duration_ms = (e.duration_ms as number) ?? 0
        action.status = action.is_error ? 'error' : 'done'
      }
      break
    }
    case 'repeat_detected': {
      const action = index.get((e.action_id as string) ?? '')
      if (action) action.repeat_previous_round = (e.previous_round as number) ?? 0
      break
    }
    case 'done':
      t.done = true
      break
    case 'error':
      t.error = (e.message as string) ?? ''
      t.done = true
      break
    default:
      break
  }
}

/** 历史会话的一条消息（宽松类型，兼容存库的完整对话） */
interface HistoryMessage {
  role: string
  content?: string
  tool_calls?: { id: string; function: { name: string; arguments: string } }[]
  tool_call_id?: string
}

/** 历史会话的一轮（用户输入 + 时间线），与实时 Turn 结构一致 */
export interface HistoryTurn {
  user: string
  timeline: Timeline
}

/** 解析工具调用参数，兼容二次包裹（与后端 agent_loop._parse_args 对齐）。 */
function parseArgs(raw: string): Record<string, unknown> {
  let args: Record<string, unknown> = {}
  try {
    args = JSON.parse(raw || '{}')
  } catch {
    return {}
  }
  if (typeof args !== 'object' || args === null || Array.isArray(args)) return {}
  const keys = Object.keys(args)
  if (keys.length === 1) {
    const key = keys[0]
    if (key === 'arguments' || key === 'args') {
      const val = args[key]
      if (typeof val === 'object' && val !== null && !Array.isArray(val)) {
        return val as Record<string, unknown>
      }
      if (typeof val === 'string') {
        try {
          const parsed = JSON.parse(val)
          if (typeof parsed === 'object' && parsed !== null && !Array.isArray(parsed)) {
            return parsed as Record<string, unknown>
          }
        } catch {
          /* ignore */
        }
      }
    }
  }
  return args
}

/** 从存库的完整对话（含工具轨迹）重建历史时间线。 */
export function messagesToTurns(messages: HistoryMessage[]): HistoryTurn[] {
  const turns: HistoryTurn[] = []
  let current: HistoryTurn | null = null
  const actionMap = new Map<string, TimelineAction>()

  for (const m of messages) {
    if (m.role === 'user') {
      current = { user: m.content || '', timeline: { rounds: [], done: true, error: '' } }
      turns.push(current)
    } else if (m.role === 'assistant' && current) {
      const round: TimelineRound = { index: current.timeline.rounds.length + 1, thought: m.content || '', actions: [] }
      for (const tc of m.tool_calls || []) {
        const args = parseArgs(tc.function?.arguments || '{}')
        const action: TimelineAction = {
          id: tc.id || '',
          name: tc.function?.name || '',
          args,
          status: 'done',
          summary: '',
          raw: '',
          is_error: false,
          duration_ms: 0,
          children: [],
        }
        round.actions.push(action)
        actionMap.set(action.id, action)
      }
      current.timeline.rounds.push(round)
    } else if (m.role === 'tool') {
      const action = actionMap.get(m.tool_call_id || '')
      if (action) {
        action.summary = m.content || ''
        action.raw = m.content || ''
      }
    }
  }
  return turns
}
