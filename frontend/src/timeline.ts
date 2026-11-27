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
