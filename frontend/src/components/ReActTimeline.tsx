import { useReducer, useRef, useState } from 'react'
import { theme } from 'antd'
import {
  BulbOutlined,
  CheckCircleFilled,
  CloseCircleFilled,
  EyeOutlined,
  LoadingOutlined,
  SyncOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons'
import ReactMarkdown from 'react-markdown'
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

  return { turns, start, apply, reset }
}

function formatDuration(ms: number): string {
  if (!ms) return ''
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`
}

/** 单个动作：工具调用 + 观察结果 + 嵌套子时间线 */
function ActionItem({ action, depth }: { action: TimelineAction; depth: number }) {
  const { token } = theme.useToken()
  const [showRaw, setShowRaw] = useState(false)

  const statusColor = action.status === 'running' ? COLOR.running : action.status === 'error' ? COLOR.error : COLOR.done
  const hasMoreRaw = action.raw.length > action.summary.length

  return (
    <div style={{ marginTop: 6, paddingLeft: 12, borderLeft: `2px solid ${token.colorBorderSecondary}` }}>
      {/* 动作行 */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
        {action.status === 'running' ? (
          <LoadingOutlined style={{ color: statusColor, fontSize: 13 }} />
        ) : action.status === 'error' ? (
          <CloseCircleFilled style={{ color: statusColor, fontSize: 13 }} />
        ) : (
          <CheckCircleFilled style={{ color: statusColor, fontSize: 13 }} />
        )}
        <ThunderboltOutlined style={{ color: token.colorTextTertiary, fontSize: 12 }} />
        <span style={{ fontWeight: 500, color: token.colorText }}>{describeTool(action.name, action.args)}</span>
        {action.duration_ms > 0 && <span style={{ color: token.colorTextTertiary, fontSize: 12 }}>{formatDuration(action.duration_ms)}</span>}
        {action.repeat_previous_round !== undefined && (
          <span style={{ color: COLOR.warn, fontSize: 12 }}>
            <SyncOutlined /> 重复调用（R{action.repeat_previous_round}）
          </span>
        )}
      </div>

      {/* 观察结果 */}
      {action.summary && (
        <div style={{ marginTop: 4, fontSize: 12.5, color: action.is_error ? COLOR.error : token.colorTextSecondary }}>
          <EyeOutlined style={{ marginRight: 4 }} />
          <span style={{ whiteSpace: 'pre-wrap' }}>{action.summary}</span>
          {hasMoreRaw && (
            <a
              style={{ marginLeft: 8, fontSize: 12 }}
              onClick={() => setShowRaw((v) => !v)}
            >
              {showRaw ? '[▴ 收起]' : '[▸ 原始]'}
            </a>
          )}
        </div>
      )}
      {showRaw && hasMoreRaw && (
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
          }}
        >
          {action.raw}
        </div>
      )}

      {/* 嵌套子时间线（sub agent 轮次上抛） */}
      {action.children.length > 0 && (
        <div style={{ marginTop: 6 }}>
          <RoundList rounds={action.children} depth={depth + 1} done={false} />
        </div>
      )}
    </div>
  )
}

/** 轮次列表（递归：顶层或某动作的嵌套子时间线） */
function RoundList({ rounds, depth, done }: { rounds: TimelineRound[]; depth: number; done: boolean }) {
  return (
    <div>
      {rounds.map((r, i) => {
        const isLast = i === rounds.length - 1
        const isFinal = r.actions.length === 0
        return <Round key={r.index} round={r} depth={depth} isLast={isLast} isFinal={isFinal} done={done} />
      })}
    </div>
  )
}

/** 单轮：Thought + 若干 Action */
function Round({ round, depth, isLast, isFinal, done }: { round: TimelineRound; depth: number; isLast: boolean; isFinal: boolean; done: boolean }) {
  const { token } = theme.useToken()

  // 纯文本轮（无动作）= 最终答复/结论
  if (isFinal) {
    return (
      <div style={{ marginTop: 8 }}>
        {done && (
          <div style={{ fontSize: 12, color: COLOR.done, marginBottom: 4, fontWeight: 500 }}>
            <CheckCircleFilled style={{ marginRight: 4 }} />
            Final Answer
          </div>
        )}
        <div style={{ lineHeight: 1.7, fontSize: 14, color: token.colorText }}>
          <ReactMarkdown>{round.thought}</ReactMarkdown>
        </div>
      </div>
    )
  }

  return (
    <div style={{ marginTop: 10 }}>
      {/* 轮次标签 */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 2 }}>
        <span
          style={{
            fontSize: 11,
            fontWeight: 600,
            color: token.colorTextTertiary,
            background: token.colorFillQuaternary,
            borderRadius: 6,
            padding: '1px 7px',
          }}
        >
          R{round.index}
        </span>
        {isLast && !done && <LoadingOutlined style={{ color: COLOR.running, fontSize: 12 }} />}
      </div>

      {/* Thought */}
      {round.thought.trim() && (
        <div style={{ display: 'flex', gap: 6, fontSize: 13, color: token.colorTextSecondary }}>
          <BulbOutlined style={{ color: token.colorTextTertiary, fontSize: 12, marginTop: 4 }} />
          <div style={{ lineHeight: 1.6, flex: 1 }}>
            <ReactMarkdown>{round.thought}</ReactMarkdown>
          </div>
        </div>
      )}

      {/* Actions */}
      {round.actions.map((a) => (
        <ActionItem key={a.id} action={a} depth={depth} />
      ))}
    </div>
  )
}

/** ReAct 时间线：统一渲染 lead / sub agent / skill 的执行过程 */
export default function ReActTimeline({ timeline }: { timeline: Timeline }) {
  const { token } = theme.useToken()

  if (timeline.rounds.length === 0 && !timeline.error) {
    return null
  }

  const totalRounds = timeline.rounds.length
  const status = timeline.done ? (timeline.error ? '出错' : '已收敛') : '执行中'

  return (
    <div>
      {/* 头部：轮次计数 + 状态 */}
      <div style={{ fontSize: 12, color: token.colorTextTertiary, marginBottom: 6 }}>
        {totalRounds > 0 && <span>已进行 {totalRounds} 轮 · </span>}
        <span style={{ color: timeline.error ? COLOR.error : timeline.done ? COLOR.done : COLOR.running }}>{status}</span>
      </div>

      <RoundList rounds={timeline.rounds} depth={0} done={timeline.done} />

      {timeline.error && (
        <div style={{ marginTop: 8, color: COLOR.error, fontSize: 13, whiteSpace: 'pre-wrap' }}>错误：{timeline.error}</div>
      )}
    </div>
  )
}
