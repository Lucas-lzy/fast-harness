import { useEffect, useRef, useState } from 'react'
import { Avatar, Button, Input, Select, Switch, Tag, theme, message } from 'antd'
import { FolderOpenOutlined, PlusOutlined, QuestionOutlined, RobotOutlined, SendOutlined, ThunderboltOutlined, UserOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { LeadAgent, Skill } from '../api'
import ReActTimeline, { useTimelineChat } from '../components/ReActTimeline'
import { messagesToTurns } from '../timeline'

interface ConfirmReq {
  id: string
  kind: string
  title: string
  description: string
  options: string[]
  detail: Record<string, string>
}
interface AskReq {
  id: string
  question: string
  options: string[]
  recommendation: string
}

const OPTION_LABELS: Record<string, string> = {
  allow_once: '允许',
  allow_session: '当前会话允许',
  allow_permanent: '永久允许',
  deny: '取消',
}

interface Props {
  agentId: string
  sessionId: string
  onAgentChange: (id: string) => void
  onNewSession: () => void
  onEnsureSession: () => Promise<string>
  onSessionTitle: (sid: string, title: string) => void
}

/** 对话页：历史消息 + ReAct 实时时间线 + 输入框 */
export default function ChatPage({ agentId, sessionId, onAgentChange, onNewSession, onEnsureSession, onSessionTitle }: Props) {
  const { token } = theme.useToken()
  const [agents, setAgents] = useState<LeadAgent[]>([])
  const [skills, setSkills] = useState<Skill[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [autoAuth, setAutoAuth] = useState(false)
  const [sheetOpen, setSheetOpen] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [askOpen, setAskOpen] = useState(false)
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const [askReq, setAskReq] = useState<AskReq | null>(null)
  const [askInput, setAskInput] = useState('')
  const wsRef = useRef<WebSocket | null>(null)
  // 首条消息会触发新建会话（sessionId 空→新 id），此标记让随后的 useEffect 跳过 reset，
  // 避免把 send 里刚 start 的 turn 清掉（否则对话区无反应却会弹确认框）
  const skipResetRef = useRef(false)
  const { turns, start, apply, reset, load } = useTimelineChat()

  const currentAgent = agents.find((a) => a.id === agentId)
  const skillNames = skills.filter((s) => currentAgent?.enabled_skill_ids.includes(s.id)).map((s) => s.name)
  const capabilities = ['代码执行', '网络搜索', '文件管理', '任务委派', ...skillNames, ...(currentAgent?.authorized_mcp_tools ?? [])]

  useEffect(() => {
    api.listLeadAgents().then(setAgents).catch((e) => message.error(String(e)))
    api.listSkills().then(setSkills).catch(() => setSkills([]))
  }, [])

  // 会话切换时加载历史消息（重建工具轨迹），并清空上一会话的实时时间线
  useEffect(() => {
    // 首条消息新建会话导致的 sessionId 变化：turn 已在 send 中 start，跳过 reset 与历史加载
    if (skipResetRef.current) {
      skipResetRef.current = false
      return
    }
    reset()
    if (sessionId) {
      api
        .getSession(sessionId)
        .then((s) => load(messagesToTurns(s.messages)))
        .catch(() => load([]))
    }
  }, [sessionId])

  useEffect(() => {
    const ws = new WebSocket(`ws://${location.host}/ws/chat`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data)
      if (data.type === 'confirm_request') {
        setConfirmReq(data)
        setSheetOpen(true)
        setPreviewOpen(false)
      } else if (data.type === 'ask_request') {
        setAskReq(data)
        setAskInput('')
        setAskOpen(true)
      } else if (data.type === 'session_title') {
        onSessionTitle(data.session_id as string, data.title as string)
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

  const send = async () => {
    if (!input.trim() || !agentId) return
    // 新会话首次发送时才创建会话记录；此时会改变 sessionId 触发上面的 reset，需标记跳过
    if (!sessionId) skipResetRef.current = true
    try {
      const sid = await onEnsureSession()
      start(input)
      setInput('')
      setBusy(true)
      wsRef.current?.send(JSON.stringify({ type: 'user_message', lead_agent_id: agentId, content: input, session_id: sid }))
    } catch (e) {
      skipResetRef.current = false
      setBusy(false)
      message.error(String(e))
    }
  }

  const toggleAutoAuth = (v: boolean) => {
    setAutoAuth(v)
    wsRef.current?.send(JSON.stringify({ type: 'auto_authorize', value: v }))
  }

  const respond = (choice: string) => {
    if (confirmReq) wsRef.current?.send(JSON.stringify({ type: 'confirm_response', id: confirmReq.id, choice }))
    setSheetOpen(false)
    setTimeout(() => {
      setConfirmReq(null)
      setPreviewOpen(false)
    }, 300)
  }
  const respondAsk = (answer: string) => {
    if (askReq) wsRef.current?.send(JSON.stringify({ type: 'ask_response', id: askReq.id, answer }))
    setAskOpen(false)
    setTimeout(() => {
      setAskReq(null)
      setAskInput('')
    }, 300)
  }

  const isEmpty = turns.length === 0

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      {/* 上部内容渲染区 */}
      <div className="chat-scroll" style={{ flex: 1, overflowY: 'auto', padding: '28px 20px', minHeight: 0 }}>
        <div style={{ maxWidth: 820, margin: '0 auto' }}>
          {isEmpty && (
            <div style={{ textAlign: 'center', marginTop: '8vh' }}>
              <div
                style={{
                  width: 88,
                  height: 88,
                  borderRadius: '50%',
                  margin: '0 auto',
                  background: `linear-gradient(135deg, ${token.colorPrimary}, #7c3aed)`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  boxShadow: '0 10px 28px rgba(0,0,0,0.16)',
                }}
              >
                <RobotOutlined style={{ fontSize: 44, color: '#fff' }} />
              </div>
              <div style={{ marginTop: 20, fontSize: 24, fontWeight: 600, color: token.colorText }}>
                {agentId ? currentAgent?.name ?? '...' : '请先选择智能体'}
              </div>
              <div style={{ marginTop: 8, fontSize: 14, color: token.colorTextTertiary, maxWidth: 480, marginLeft: 'auto', marginRight: 'auto' }}>
                {currentAgent?.description || '我可以帮你写代码、查资料、操作浏览器、执行任务等。'}
              </div>
              {agentId && (
                <div style={{ marginTop: 20, display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', maxWidth: 560, marginLeft: 'auto', marginRight: 'auto' }}>
                  {capabilities.map((c) => (
                    <Tag key={c} style={{ borderRadius: 999, padding: '3px 12px', fontSize: 12, color: token.colorTextSecondary }}>
                      {c}
                    </Tag>
                  ))}
                </div>
              )}
            </div>
          )}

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
              {/* agent 执行时间线（圆角气泡） */}
              <div style={{ display: 'flex', gap: 10 }}>
                <Avatar size={32} icon={<RobotOutlined />} style={{ background: token.colorPrimary, flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0, maxWidth: '72%', padding: '12px 16px', borderRadius: 12, background: token.colorBgContainer, border: `1px solid ${token.colorBorderSecondary}` }}>
                  <ReActTimeline timeline={turn.timeline} />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 下部输入框区 */}
      <div style={{ padding: '12px 20px 20px', borderTop: `1px solid ${token.colorBorderSecondary}`, position: 'relative' }}>
        {/* 确认弹框：从输入框上方滑出 */}
        <div
          style={{
            position: 'absolute',
            bottom: 'calc(100% + 8px)',
            left: 0,
            right: 0,
            transform: sheetOpen ? 'translateY(0)' : 'translateY(130%)',
            opacity: sheetOpen ? 1 : 0,
            transition: 'transform 0.3s ease-out, opacity 0.3s ease-out',
            zIndex: 10,
            pointerEvents: sheetOpen ? 'auto' : 'none',
            maxHeight: '40vh',
            overflowY: 'auto',
          }}
        >
          {confirmReq && (
            <div style={{ maxWidth: 720, margin: '0 auto' }}>
              <div style={{ background: token.colorBgContainer, border: `1px solid ${token.colorBorderSecondary}`, borderRadius: 12, boxShadow: '0 -6px 24px rgba(0,0,0,0.10)', padding: '12px 16px' }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
                  <div
                    style={{
                      width: 36,
                      height: 36,
                      borderRadius: 10,
                      background: confirmReq.kind === 'path_outside' ? token.colorPrimary : '#f59e0b',
                      color: '#fff',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      flexShrink: 0,
                      fontSize: 16,
                    }}
                  >
                    {confirmReq.kind === 'path_outside' ? <FolderOpenOutlined /> : <ThunderboltOutlined />}
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: 14, lineHeight: 1.4 }}>{confirmReq.title}</div>
                    <div style={{ fontSize: 12, color: token.colorTextTertiary, marginTop: 3, lineHeight: 1.5, whiteSpace: 'pre-wrap' }}>{confirmReq.description}</div>
                    {Object.keys(confirmReq.detail).length > 0 && (
                      <div style={{ marginTop: 6 }}>
                        <a style={{ fontSize: 12 }} onClick={() => setPreviewOpen((v) => !v)}>
                          {previewOpen ? '收起参数 ▲' : '查看参数 ▼'}
                        </a>
                        {previewOpen && (
                          <div style={{ background: token.colorFillQuaternary, borderRadius: 8, padding: '8px 12px', fontSize: 12, marginTop: 6, maxHeight: 160, overflowY: 'auto', overflowX: 'hidden' }}>
                            {Object.entries(confirmReq.detail).map(([k, v]) => (
                              <div key={k} style={{ marginBottom: 8 }}>
                                <div style={{ color: token.colorTextTertiary, fontSize: 11, marginBottom: 3 }}>{k}</div>
                                <div style={{ fontFamily: 'Consolas, "Courier New", monospace', whiteSpace: 'pre-wrap', wordBreak: 'break-all', overflowWrap: 'break-word', minWidth: 0, background: token.colorBgContainer, borderRadius: 6, padding: '6px 10px', lineHeight: 1.5 }}>
                                  {v}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: 6, flexShrink: 0, alignItems: 'center' }}>
                    {confirmReq.options.map((opt) => (
                      <Button key={opt} size="small" type={opt === 'deny' ? 'default' : 'primary'} danger={opt === 'deny'} onClick={() => respond(opt)}>
                        {OPTION_LABELS[opt] ?? opt}
                      </Button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
        {/* 反问弹框：从输入框上方滑出（蓝色区分） */}
        <div
          style={{
            position: 'absolute',
            bottom: 'calc(100% + 8px)',
            left: 0,
            right: 0,
            transform: askOpen ? 'translateY(0)' : 'translateY(130%)',
            opacity: askOpen ? 1 : 0,
            transition: 'transform 0.3s ease-out, opacity 0.3s ease-out',
            zIndex: 10,
            pointerEvents: askOpen ? 'auto' : 'none',
          }}
        >
          {askReq && (
            <div style={{ maxWidth: 720, margin: '0 auto' }}>
              <div style={{ background: token.colorBgContainer, border: `1px solid ${token.colorBorderSecondary}`, borderRadius: 12, boxShadow: '0 -6px 24px rgba(0,0,0,0.10)', padding: '12px 16px' }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
                  <div style={{ width: 36, height: 36, borderRadius: 10, background: '#3b82f6', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, fontSize: 16 }}>
                    <QuestionOutlined />
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>需要澄清</div>
                    <div style={{ fontSize: 12, color: token.colorTextTertiary, marginTop: 3, whiteSpace: 'pre-wrap' }}>{askReq.question}</div>
                    {askReq.options.length > 0 && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
                        {askReq.options.map((opt, i) => (
                          <Button key={i} size="small" type={opt === askReq.recommendation ? 'primary' : 'default'} onClick={() => respondAsk(opt)}>
                            {opt}
                            {opt === askReq.recommendation ? '（推荐）' : ''}
                          </Button>
                        ))}
                      </div>
                    )}
                    <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
                      <Input size="small" value={askInput} onChange={(e) => setAskInput(e.target.value)} onPressEnter={() => respondAsk(askInput)} placeholder="或自己输入答案" style={{ flex: 1 }} />
                      <Button size="small" type="primary" onClick={() => respondAsk(askInput)}>发送</Button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
        <div style={{ maxWidth: 820, margin: '0 auto' }}>
          <div style={{ display: 'flex', gap: 8, marginBottom: 10, alignItems: 'center' }}>
            <Button icon={<PlusOutlined />} onClick={onNewSession} disabled={!agentId} style={{ borderRadius: 8 }}>
              新建会话
            </Button>
            <Select
              style={{ width: 220 }}
              placeholder="智能体选择"
              value={agentId || undefined}
              onChange={onAgentChange}
              options={agents.map((a) => ({
                value: a.id,
                label: (
                  <span>
                    <RobotOutlined style={{ marginRight: 6, color: token.colorPrimary }} />
                    {a.name}
                  </span>
                ),
              }))}
            />
            <span style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: token.colorTextSecondary }}>
              <Switch size="small" checked={autoAuth} onChange={toggleAutoAuth} />
              自动授权
            </span>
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

    </div>
  )
}
