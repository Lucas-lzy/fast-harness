import { useEffect, useRef, useState } from 'react'
import { Button, Input, Modal, Tag, message, theme } from 'antd'
import { ArrowLeftOutlined, SendOutlined } from '@ant-design/icons'
import ReactMarkdown from 'react-markdown'
import { api } from '../api'
import type { Skill } from '../api'
import { describeTool } from '../utils'

interface Props {
  skillId: string
  onBack: () => void
}

interface ChatMsg {
  role: 'user' | 'assistant' | 'error'
  content: string
}

interface ConfirmReq {
  id: string
  kind: string
  description: string
  options: string[]
}

const OPTION_LABELS: Record<string, string> = {
  allow_once: '仅本次允许',
  allow_session: '本次会话不再询问',
  allow_permanent: '永久允许',
  deny: '拒绝',
}

/** skill 调试页：对话形式，展示 LLM 详细执行过程 */
export default function SkillDebug({ skillId, onBack }: Props) {
  const { token } = theme.useToken()
  const [skill, setSkill] = useState<Skill | null>(null)
  const [chat, setChat] = useState<ChatMsg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  // 单个「当前工具」轮播指示（每次 tool_call 覆盖）
  const [currentTool, setCurrentTool] = useState('')
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    api.getSkill(skillId).then(setSkill).catch((e) => message.error(String(e)))
  }, [skillId])

  useEffect(() => {
    const ws = new WebSocket(`ws://${location.host}/ws/skill-debug`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data)
      if (data.type === 'token') {
        append('assistant', data.content)
      } else if (data.type === 'tool_call') {
        setCurrentTool(describeTool(data.name, data.args || {}))
      } else if (data.type === 'confirm_request') {
        setConfirmReq(data)
      } else if (data.type === 'done') {
        setBusy(false)
        setCurrentTool('')
      } else if (data.type === 'error') {
        setBusy(false)
        setCurrentTool('')
        append('error', data.message)
      }
    }
    return () => ws.close()
  }, [])

  const append = (role: ChatMsg['role'], content: string) => {
    setChat((m) => {
      const last = m[m.length - 1]
      if (last && last.role === role) {
        return [...m.slice(0, -1), { ...last, content: last.content + content }]
      }
      return [...m, { role, content }]
    })
  }

  const send = () => {
    if (!input.trim()) return
    setChat((m) => [...m, { role: 'user', content: input }])
    setBusy(true)
    wsRef.current?.send(JSON.stringify({ type: 'skill_instruction', skill_id: skillId, instruction: input }))
    setInput('')
  }

  const respond = (choice: string) => {
    if (confirmReq) wsRef.current?.send(JSON.stringify({ type: 'confirm_response', id: confirmReq.id, choice }))
    setConfirmReq(null)
  }

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '12px 20px', borderBottom: '1px solid rgba(128,128,128,0.12)', display: 'flex', alignItems: 'center', gap: 12 }}>
        <Button type="text" icon={<ArrowLeftOutlined />} onClick={onBack}>
          返回
        </Button>
        <b>调试 {skill?.name}</b>
        <Tag color="blue">skill 调试</Tag>
      </div>

      <div className="chat-scroll" style={{ flex: 1, overflowY: 'auto', padding: 20, minHeight: 0 }}>
        <div style={{ maxWidth: 820, margin: '0 auto' }}>
          {chat.length === 0 && (
            <div style={{ textAlign: 'center', opacity: 0.5, marginTop: 80 }}>
              输入调试指令，观察模型执行过程（如「帮我完善 SKILL.md 的指令」）
            </div>
          )}
          {chat.map((m, i) => {
            const isLastAssistant = m.role === 'assistant' && i === chat.length - 1
            return (
              <div key={i} style={{ marginBottom: 12 }}>
                {isLastAssistant && currentTool && (
                  <div style={{ fontSize: 12, color: token.colorPrimary, marginBottom: 6 }}>
                    ⚙ 正在执行：{currentTool}
                  </div>
                )}
                {m.role === 'user' && (
                  <div style={{ textAlign: 'right' }}>
                    <span style={{ display: 'inline-block', padding: '8px 12px', borderRadius: 12, background: '#6366f1', color: '#fff', whiteSpace: 'pre-wrap', maxWidth: '80%' }}>
                      {m.content}
                    </span>
                  </div>
                )}
                {m.role === 'assistant' && (
                  <div style={{ lineHeight: 1.6 }}>
                    <ReactMarkdown>{m.content}</ReactMarkdown>
                  </div>
                )}
                {m.role === 'error' && (
                  <div style={{ color: '#ff4d4f', whiteSpace: 'pre-wrap' }}>错误：{m.content}</div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      <div style={{ padding: '14px 20px 20px', borderTop: '1px solid rgba(128,128,128,0.12)' }}>
        <div style={{ maxWidth: 820, margin: '0 auto', display: 'flex', gap: 8 }}>
          <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={send} placeholder="输入调试指令" disabled={busy} style={{ borderRadius: 12 }} />
          <Button type="primary" icon={<SendOutlined />} onClick={send} disabled={busy} style={{ borderRadius: 12, height: 40, width: 48 }} />
        </div>
      </div>

      <Modal
        open={!!confirmReq}
        title={confirmReq?.kind === 'path_outside' ? '路径越界确认' : '高风险操作确认'}
        closable={false}
        maskClosable={false}
        footer={confirmReq?.options.map((opt) => (
          <Button key={opt} type={opt === 'deny' ? 'default' : 'primary'} danger={opt === 'deny'} onClick={() => respond(opt)}>
            {OPTION_LABELS[opt] ?? opt}
          </Button>
        ))}
      >
        <p style={{ whiteSpace: 'pre-wrap' }}>{confirmReq?.description}</p>
      </Modal>
    </div>
  )
}
