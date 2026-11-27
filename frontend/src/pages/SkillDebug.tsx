import { useEffect, useRef, useState } from 'react'
import { Button, Input, Modal, Tag, message, theme } from 'antd'
import { ArrowLeftOutlined, SendOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { Skill } from '../api'
import ReActTimeline, { useTimelineChat } from '../components/ReActTimeline'

interface Props {
  skillId: string
  onBack: () => void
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

/** skill 调试页：对话形式，用 ReAct 时间线展示 LLM 实时执行过程 */
export default function SkillDebug({ skillId, onBack }: Props) {
  const { token } = theme.useToken()
  const [skill, setSkill] = useState<Skill | null>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const { turns, start, apply } = useTimelineChat()

  useEffect(() => {
    api.getSkill(skillId).then(setSkill).catch((e) => message.error(String(e)))
  }, [skillId])

  useEffect(() => {
    const ws = new WebSocket(`ws://${location.host}/ws/skill-debug`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data)
      if (data.type === 'confirm_request') {
        setConfirmReq(data)
      } else {
        // 时间线事件：token / round_start / action / observation / repeat_detected / done / error
        apply(data)
        if (data.type === 'done' || data.type === 'error') setBusy(false)
      }
    }
    return () => ws.close()
  }, [])

  const send = () => {
    if (!input.trim()) return
    start(input)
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
          {turns.length === 0 && (
            <div style={{ textAlign: 'center', opacity: 0.5, marginTop: 80 }}>
              输入调试指令，观察模型执行过程（如「帮我完善 SKILL.md 的指令」）
            </div>
          )}
          {turns.map((turn, i) => (
            <div key={i} style={{ marginBottom: 18 }}>
              {/* 用户输入 */}
              <div style={{ textAlign: 'right', marginBottom: 8 }}>
                <span
                  style={{
                    display: 'inline-block',
                    padding: '8px 12px',
                    borderRadius: 12,
                    background: token.colorPrimary,
                    color: '#fff',
                    whiteSpace: 'pre-wrap',
                    maxWidth: '80%',
                    textAlign: 'left',
                  }}
                >
                  {turn.user}
                </span>
              </div>
              {/* agent 执行时间线 */}
              <ReActTimeline timeline={turn.timeline} />
            </div>
          ))}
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
