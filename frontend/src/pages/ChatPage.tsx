import { useEffect, useRef, useState } from 'react'
import { Avatar, Button, Input, Modal, Select, theme, message } from 'antd'
import { CopyOutlined, PlusOutlined, RobotOutlined, SendOutlined, UserOutlined } from '@ant-design/icons'
import ReactMarkdown from 'react-markdown'
import { api } from '../api'
import type { LeadAgent } from '../api'
import ReActTimeline, { useTimelineChat } from '../components/ReActTimeline'

interface Msg {
  role: 'user' | 'assistant' | 'error'
  content: string
}
interface ConfirmReq {
  id: string
  kind: string
  description: string
  options: string[]
}
interface AskReq {
  id: string
  question: string
  options: string[]
  recommendation: string
}

const OPTION_LABELS: Record<string, string> = {
  allow_once: '仅本次允许',
  allow_session: '本次会话不再询问',
  allow_permanent: '永久允许',
  deny: '拒绝',
}

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    message.success('已复制')
  } catch {
    message.error('复制失败')
  }
}

interface Props {
  agentId: string
  sessionId: string
  onAgentChange: (id: string) => void
  onNewSession: () => void
}

/** 对话页：历史消息 + ReAct 实时时间线 + 输入框 */
export default function ChatPage({ agentId, sessionId, onAgentChange, onNewSession }: Props) {
  const { token } = theme.useToken()
  const [agents, setAgents] = useState<LeadAgent[]>([])
  const [history, setHistory] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const [askReq, setAskReq] = useState<AskReq | null>(null)
  const [askInput, setAskInput] = useState('')
  const wsRef = useRef<WebSocket | null>(null)
  const { turns, start, apply, reset } = useTimelineChat()

  const currentAgent = agents.find((a) => a.id === agentId)

  useEffect(() => {
    api.listLeadAgents().then(setAgents).catch((e) => message.error(String(e)))
  }, [])

  // 会话切换时加载历史消息，并清空上一会话的实时时间线
  useEffect(() => {
    reset()
    if (sessionId) {
      api
        .getSession(sessionId)
        .then((s) => {
          const display = s.messages.filter((m) => m.role === 'user' || m.role === 'assistant')
          setHistory(display.map((m) => ({ role: m.role as 'user' | 'assistant', content: m.content })))
        })
        .catch(() => setHistory([]))
    } else {
      setHistory([])
    }
  }, [sessionId])

  useEffect(() => {
    const ws = new WebSocket(`ws://${location.host}/ws/chat`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data)
      if (data.type === 'confirm_request') {
        setConfirmReq(data)
      } else if (data.type === 'ask_request') {
        setAskReq(data)
        setAskInput('')
      } else {
        // 时间线事件（token/round_start/action/observation/repeat_detected/done/error）
        apply(data)
        if (data.type === 'done' || data.type === 'error') setBusy(false)
      }
    }
    ws.onerror = () => setBusy(false)
    ws.onclose = () => setBusy(false)
    return () => ws.close()
  }, [])

  const send = () => {
    if (!input.trim() || !agentId) return
    start(input)
    setInput('')
    setBusy(true)
    wsRef.current?.send(JSON.stringify({ type: 'user_message', lead_agent_id: agentId, content: input, session_id: sessionId }))
  }

  const respond = (choice: string) => {
    if (confirmReq) wsRef.current?.send(JSON.stringify({ type: 'confirm_response', id: confirmReq.id, choice }))
    setConfirmReq(null)
  }
  const respondAsk = (answer: string) => {
    if (askReq) wsRef.current?.send(JSON.stringify({ type: 'ask_response', id: askReq.id, answer }))
    setAskReq(null)
    setAskInput('')
  }

  const isEmpty = history.length === 0 && turns.length === 0

  const historyBubble = (m: Msg, i: number) => {
    const isUser = m.role === 'user'
    const isError = m.role === 'error'
    return (
      <div key={`h${i}`} style={{ display: 'flex', justifyContent: isUser ? 'flex-end' : 'flex-start', marginBottom: 18, gap: 10 }}>
        {!isUser && <Avatar size={32} icon={<RobotOutlined />} style={{ background: token.colorPrimary, flexShrink: 0 }} />}
        <div style={{ maxWidth: '72%' }}>
          <div
            style={{
              padding: '10px 14px',
              borderRadius: 12,
              background: isUser ? token.colorPrimary : isError ? 'rgba(255,77,79,0.14)' : token.colorBgContainer,
              color: isUser ? '#fff' : isError ? token.colorError : token.colorText,
              border: isUser || isError ? 'none' : `1px solid ${token.colorBorderSecondary}`,
              fontSize: 14,
              lineHeight: 1.65,
            }}
          >
            {m.role === 'assistant' ? <ReactMarkdown>{m.content}</ReactMarkdown> : <span style={{ whiteSpace: 'pre-wrap' }}>{m.content}</span>}
          </div>
          {!isUser && (
            <Button
              size="small"
              type="text"
              icon={<CopyOutlined />}
              onClick={() => copyText(m.content)}
              style={{ opacity: 0, marginTop: 2, height: 22 }}
              onMouseEnter={(e) => ((e.currentTarget as HTMLElement).style.opacity = '0.6')}
              onMouseLeave={(e) => ((e.currentTarget as HTMLElement).style.opacity = '0')}
            />
          )}
        </div>
        {isUser && <Avatar size={32} icon={<UserOutlined />} style={{ background: token.colorFillSecondary, color: token.colorText, flexShrink: 0 }} />}
      </div>
    )
  }

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* 上部内容渲染区 */}
      <div className="chat-scroll" style={{ flex: 1, overflowY: 'auto', padding: '28px 20px', minHeight: 0 }}>
        <div style={{ maxWidth: 820, margin: '0 auto' }}>
          {isEmpty && (
            <div style={{ textAlign: 'center', marginTop: '14vh' }}>
              <div style={{ fontSize: 26, fontWeight: 600, color: token.colorText }}>
                {agentId ? `你好，我是 ${currentAgent?.name ?? '...'}` : '请先选择智能体'}
              </div>
              <div style={{ marginTop: 12, fontSize: 14, color: token.colorTextTertiary, maxWidth: 420, margin: '12px auto 0' }}>
                {currentAgent?.description || '我可以帮你写代码、查资料、操作浏览器、执行任务等。'}
              </div>
            </div>
          )}

          {history.map(historyBubble)}

          {turns.map((turn, i) => (
            <div key={`t${i}`} style={{ marginBottom: 18 }}>
              {/* 用户输入 */}
              <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 10, gap: 10 }}>
                <div
                  style={{
                    maxWidth: '72%',
                    padding: '10px 14px',
                    borderRadius: 12,
                    background: token.colorPrimary,
                    color: '#fff',
                    fontSize: 14,
                    lineHeight: 1.65,
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  {turn.user}
                </div>
                <Avatar size={32} icon={<UserOutlined />} style={{ background: token.colorFillSecondary, color: token.colorText, flexShrink: 0 }} />
              </div>
              {/* agent 执行时间线 */}
              <div style={{ display: 'flex', gap: 10 }}>
                <Avatar size={32} icon={<RobotOutlined />} style={{ background: token.colorPrimary, flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <ReActTimeline timeline={turn.timeline} />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 下部输入框区 */}
      <div style={{ padding: '12px 20px 20px', borderTop: `1px solid ${token.colorBorderSecondary}` }}>
        <div style={{ maxWidth: 820, margin: '0 auto' }}>
          <div style={{ display: 'flex', gap: 8, marginBottom: 10, alignItems: 'center' }}>
            <Button icon={<PlusOutlined />} onClick={onNewSession} disabled={!agentId} style={{ borderRadius: 8 }}>
              新建会话
            </Button>
            <Select
              style={{ width: 200 }}
              placeholder="智能体选择"
              value={agentId || undefined}
              onChange={onAgentChange}
              options={agents.map((a) => ({ value: a.id, label: a.name }))}
            />
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end' }}>
            <Input.TextArea
              autoSize={{ minRows: 1, maxRows: 6 }}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onPressEnter={(e) => {
                if (!e.shiftKey) {
                  e.preventDefault()
                  send()
                }
              }}
              placeholder="输入消息，Enter 发送，Shift+Enter 换行"
              disabled={!agentId}
              style={{ borderRadius: 14, padding: '11px 16px', fontSize: 14 }}
            />
            <Button type="primary" icon={<SendOutlined />} onClick={send} disabled={busy || !agentId} style={{ borderRadius: 12, height: 44, width: 48 }} />
          </div>
        </div>
      </div>

      {/* 高风险确认 */}
      <Modal
        open={!!confirmReq}
        title={confirmReq?.kind === 'path_outside' ? '路径越界确认' : '高风险操作确认'}
        closable={false}
        maskClosable={false}
        footer={
          confirmReq
            ? confirmReq.options.map((opt) => (
                <Button key={opt} type={opt === 'deny' ? 'default' : 'primary'} danger={opt === 'deny'} onClick={() => respond(opt)}>
                  {OPTION_LABELS[opt] ?? opt}
                </Button>
              ))
            : null
        }
      >
        <p style={{ whiteSpace: 'pre-wrap' }}>{confirmReq?.description}</p>
      </Modal>

      {/* 反问 */}
      <Modal open={!!askReq} title="需要澄清" closable={false} maskClosable={false} footer={null}>
        <p>{askReq?.question}</p>
        {askReq && askReq.options.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
            {askReq.options.map((opt, i) => (
              <Button key={i} type={opt === askReq.recommendation ? 'primary' : 'default'} onClick={() => respondAsk(opt)}>
                {opt}
                {opt === askReq.recommendation ? '（推荐）' : ''}
              </Button>
            ))}
          </div>
        )}
        <Input.Search placeholder="或自己输入答案" value={askInput} onChange={(e) => setAskInput(e.target.value)} onSearch={respondAsk} enterButton="发送" />
      </Modal>
    </div>
  )
}
