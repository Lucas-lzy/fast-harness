import { useEffect, useReducer, useRef, useState } from 'react'
import { theme } from 'antd'
import {
  BulbOutlined,
  CheckCircleFilled,
  CloseCircleFilled,
  DownOutlined,
  EyeOutlined,
  LoadingOutlined,
  SyncOutlined,
  ThunderboltOutlined,
  UpOutlined,
} from '@ant-design/icons'
import Markdown from './Markdown'
import { applyEvent, createTimeline } from '../timeline'
import type { Timeline, TimelineAction, TimelineEvent, TimelineRound } from '../timeline'
import { describeTool } from '../utils'

// 状态色（设计稿统一视觉语言）
const COLOR = {
  done: '#22C55E',
  running: '#3B82F6',
  pending: '#9CA3AF',
  error: '#EF4444',
  warn: '#F59E0B',
}

/** 一轮对话：一次用户输入 + 对应的 agent 执行时间线 */
export interface Turn {
  user: string
  timeline: Timeline
}

/** 时间线对话 hook：维护多轮（用户输入 + 时间线），事件归并到当前轮 */
export function useTimelineChat() {
  const [turns, setTurns] = useState<Turn[]>([])
  const currentRef = useRef<Turn | null>(null)
  const [, force] = useReducer((x: number) => x + 1, 0)

  const start = (user: string) => {
    const turn: Turn = { user, timeline: createTimeline() }
    currentRef.current = turn
    setTurns((prev) => [...prev, turn])
  }

  const apply = (e: TimelineEvent) => {
    if (!currentRef.current) return
    applyEvent(currentRef.current.timeline, e)
    force()
  }

  const reset = () => {
    currentRef.current = null
    setTurns([])
  }

  const load = (historyTurns: Turn[]) => {
    currentRef.current = null
    setTurns(historyTurns)
  }

  return { turns, start, apply, reset, load }
}

function formatDuration(ms: number): string {
  if (!ms) return ''
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`
}

/** 思考块：默认折叠，流式时自动展开 */
function ThoughtBlock({ thought, live }: { thought: string; live: boolean }) {
  const { token } = theme.useToken()
  const [open, setOpen] = useState(false)
  const expanded = live || open

  return (
    <div style={{ margin: '4px 0' }}>
      <div
        onClick={() => setOpen((v) => !v)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          fontSize: 12.5,
          color: token.colorTextTertiary,
          cursor: 'pointer',
          userSelect: 'none',
        }}
      >
        <BulbOutlined />
        <span>{live ? '思考中…' : '思考'}</span>
        {live && <LoadingOutlined style={{ fontSize: 11 }} />}
        {expanded ? <UpOutlined style={{ fontSize: 10 }} /> : <DownOutlined style={{ fontSize: 10 }} />}
      </div>
      {expanded && (
        <div
          style={{
            marginTop: 4,
            padding: '8px 12px',
            borderRadius: 8,
            background: token.colorFillQuaternary,
            fontSize: 13,
            lineHeight: 1.6,
            color: token.colorTextSecondary,
          }}
        >
          <Markdown>{thought}</Markdown>
        </div>
      )}
    </div>
  )
}

/** 工具活动：紧凑一行 chip，默认折叠，运行中自动展开 */
function ToolChip({ action }: { action: TimelineAction }) {
  const { token } = theme.useToken()
  const [open, setOpen] = useState(false)
  const running = action.status === 'running'
  const expanded = running || open

  const statusColor = running ? COLOR.running : action.status === 'error' ? COLOR.error : COLOR.done

  return (
    <div style={{ margin: '3px 0' }}>
      <div
        onClick={() => setOpen((v) => !v)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 7,
          fontSize: 12.5,
          color: token.colorText,
          cursor: 'pointer',
          padding: '3px 10px',
          borderRadius: 14,
          border: `1px solid ${token.colorBorderSecondary}`,
          background: token.colorBgContainer,
          userSelect: 'none',
          maxWidth: '100%',
        }}
      >
        {running ? (
          <LoadingOutlined style={{ color: statusColor, fontSize: 12 }} />
        ) : action.status === 'error' ? (
          <CloseCircleFilled style={{ color: statusColor, fontSize: 12 }} />
        ) : (
          <CheckCircleFilled style={{ color: statusColor, fontSize: 12 }} />
        )}
        <ThunderboltOutlined style={{ color: token.colorTextTertiary, fontSize: 11 }} />
        <span style={{ whiteSpace: 'normal', overflowWrap: 'break-word', wordBreak: 'break-word', minWidth: 0 }}>{describeTool(action.name, action.args)}</span>
        {action.duration_ms > 0 && <span style={{ color: token.colorTextTertiary, fontSize: 11 }}>{formatDuration(action.duration_ms)}</span>}
        {action.repeat_previous_round !== undefined && (
          <span style={{ color: COLOR.warn, fontSize: 11 }}>
            <SyncOutlined /> 重复
          </span>
        )}
        {expanded ? <UpOutlined style={{ fontSize: 10, color: token.colorTextTertiary }} /> : <DownOutlined style={{ fontSize: 10, color: token.colorTextTertiary }} />}
      </div>

      {expanded && (
        <div style={{ marginTop: 4, paddingLeft: 12, borderLeft: `2px solid ${token.colorBorderSecondary}`, fontSize: 12.5 }}>
          {Object.keys(action.args).length > 0 && (
            <div style={{ color: token.colorTextTertiary, fontFamily: 'Consolas, "Courier New", monospace', fontSize: 12, marginBottom: 4, whiteSpace: 'pre-wrap', wordBreak: 'break-all', overflowWrap: 'break-word', minWidth: 0 }}>
              {JSON.stringify(action.args, null, 2)}
            </div>
          )}
          {action.summary && (
            <div style={{ color: action.is_error ? COLOR.error : token.colorTextSecondary, whiteSpace: 'pre-wrap', overflowWrap: 'break-word', wordBreak: 'break-word', minWidth: 0 }}>
              <EyeOutlined style={{ marginRight: 4 }} />
              {action.summary}
            </div>
          )}
          {action.raw && action.raw.length > action.summary.length && <RawBlock raw={action.raw} />}
          {action.children.length > 0 && (
            <div style={{ marginTop: 6 }}>
              <Stream rounds={action.children} done={false} />
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/** 观察原始输出（可折叠） */
function RawBlock({ raw }: { raw: string }) {
  const { token } = theme.useToken()
  const [show, setShow] = useState(false)
  return (
    <div style={{ marginTop: 2 }}>
      <a style={{ fontSize: 11 }} onClick={() => setShow((v) => !v)}>
        {show ? '[▴ 收起原始]' : '[▸ 原始]'}
      </a>
      {show && (
        <div
          style={{
            marginTop: 4,
            fontSize: 12,
            whiteSpace: 'pre-wrap',
            color: token.colorTextSecondary,
            background: token.colorFillQuaternary,
            borderRadius: 6,
            padding: '6px 10px',
            maxHeight: 260,
            overflowY: 'auto',
            overflowX: 'hidden',
            overflowWrap: 'break-word',
            wordBreak: 'break-all',
            minWidth: 0,
            fontFamily: 'Consolas, "Courier New", monospace',
          }}
        >
          {raw}
        </div>
      )}
    </div>
  )
}

/** 最终答复：主体内容，突出展示 */
function FinalAnswer({ thought, done }: { thought: string; done: boolean }) {
  const { token } = theme.useToken()
  return (
    <div style={{ marginTop: 6 }}>
      {done && (
        <div style={{ fontSize: 12, color: COLOR.done, marginBottom: 4, fontWeight: 500 }}>
          <CheckCircleFilled style={{ marginRight: 4 }} />
          已完成
        </div>
      )}
      <div style={{ lineHeight: 1.7, fontSize: 14, color: token.colorText }}>
        <Markdown>{thought}</Markdown>
      </div>
    </div>
  )
}

/** 平铺事件流：思考块 + 工具 chip（供过程块内部 / 嵌套子时间线使用） */
function Stream({ rounds, done }: { rounds: TimelineRound[]; done: boolean }) {
  return (
    <div>
      {rounds.map((round, i) => {
        const isLast = i === rounds.length - 1
        return (
          <div key={round.index}>
            {round.thought.trim() && <ThoughtBlock thought={round.thought} live={isLast && !done} />}
            {round.actions.map((a) => (
              <ToolChip key={a.id} action={a} />
            ))}
          </div>
        )
      })}
    </div>
  )
}

/** 执行过程块：整个执行过程折叠成一行（运行中自动展开、结束自动收拢） */
function ProcessBlock({ rounds, done }: { rounds: TimelineRound[]; done: boolean }) {
  const { token } = theme.useToken()
  const [open, setOpen] = useState(true)

  // 结束时自动收拢为一行
  useEffect(() => {
    if (done) setOpen(false)
  }, [done])

  const totalTools = rounds.reduce((s, r) => s + r.actions.length, 0)
  const totalMs = rounds.reduce((s, r) => s + r.actions.reduce((a, x) => a + x.duration_ms, 0), 0)
  const dur = totalMs > 0 ? formatDuration(totalMs) : ''

  return (
    <div style={{ margin: '4px 0' }}>
      <div
        onClick={() => setOpen((v) => !v)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 7,
          fontSize: 12.5,
          color: token.colorTextSecondary,
          cursor: 'pointer',
          userSelect: 'none',
          padding: '3px 10px',
          borderRadius: 8,
          background: token.colorFillQuaternary,
        }}
      >
        {!done && <LoadingOutlined style={{ color: COLOR.running, fontSize: 12 }} />}
        <ThunderboltOutlined style={{ fontSize: 11 }} />
        <span>{done ? '执行过程' : '执行中'}</span>
        <span style={{ opacity: 0.7 }}>· {totalTools} 步</span>
        {done && dur && <span style={{ opacity: 0.7 }}>· {dur}</span>}
        {open ? <UpOutlined style={{ fontSize: 10 }} /> : <DownOutlined style={{ fontSize: 10 }} />}
      </div>
      {open && (
        <div style={{ marginTop: 4, paddingLeft: 4 }}>
          <Stream rounds={rounds} done={done} />
        </div>
      )}
    </div>
  )
}

/** 当前执行状态文案 */
function currentStatus(timeline: Timeline): { text: string; color: string } {
  if (timeline.error) return { text: '出错', color: COLOR.error }
  if (timeline.done) return { text: '已完成', color: COLOR.done }
  for (let i = timeline.rounds.length - 1; i >= 0; i--) {
    for (const a of timeline.rounds[i].actions) {
      if (a.status === 'running') return { text: describeTool(a.name, a.args), color: COLOR.running }
    }
  }
  return { text: '正在思考…', color: COLOR.running }
}

/** ReAct 时间线：状态行 + 执行过程块（可折叠） + 最终答复 */
export default function ReActTimeline({ timeline }: { timeline: Timeline }) {
  const { token } = theme.useToken()

  if (timeline.rounds.length === 0 && !timeline.error) {
    return null
  }

  const status = currentStatus(timeline)
  const lastRound = timeline.rounds[timeline.rounds.length - 1]
  const hasFinal = !!lastRound && lastRound.actions.length === 0
  const processRounds = hasFinal ? timeline.rounds.slice(0, -1) : timeline.rounds
  const finalThought = hasFinal ? lastRound.thought : ''

  return (
    <div>
      {/* 状态行 */}
      <div style={{ fontSize: 12, color: token.colorTextTertiary, marginBottom: 6, display: 'flex', alignItems: 'center', gap: 6 }}>
        {!timeline.done && <LoadingOutlined style={{ color: status.color, fontSize: 12 }} />}
        <span style={{ color: status.color }}>{status.text}</span>
      </div>

      {/* 执行过程块 */}
      {processRounds.length > 0 && <ProcessBlock rounds={processRounds} done={timeline.done} />}

      {/* 最终答复 */}
      {hasFinal && <FinalAnswer thought={finalThought} done={timeline.done} />}

      {timeline.error && (
        <div style={{ marginTop: 8, color: COLOR.error, fontSize: 13, whiteSpace: 'pre-wrap' }}>错误：{timeline.error}</div>
      )}
    </div>
  )
}
