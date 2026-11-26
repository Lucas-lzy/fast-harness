import { useEffect, useRef, useState } from 'react'
import { Button, Input, Modal, Tree, message } from 'antd'
import { ArrowLeftOutlined, BugOutlined, SaveOutlined, SendOutlined } from '@ant-design/icons'
import type { DataNode } from 'antd/es/tree'
import { api } from '../api'
import type { Skill } from '../api'

interface Props {
  skillId: string
  onBack: () => void
  onDebug: () => void
}

interface ChatMsg {
  role: 'user' | 'assistant' | 'tool' | 'error'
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

function buildTree(files: string[]): DataNode[] {
  const root: DataNode[] = []
  const map = new Map<string, DataNode>()
  for (const f of files) {
    const parts = f.split('/')
    let parent = root
    let prefix = ''
    for (const part of parts) {
      prefix = prefix ? `${prefix}/${part}` : part
      if (!map.has(prefix)) {
        const node: DataNode = { key: prefix, title: part }
        map.set(prefix, node)
        parent.push(node)
      }
      const node = map.get(prefix)!
      if (!node.children) node.children = []
      parent = node.children
    }
  }
  const clean = (nodes: DataNode[]): DataNode[] =>
    nodes.map((n) => (n.children && n.children.length ? { ...n, children: clean(n.children) } : { ...n, children: undefined }))
  return clean(root)
}

/** skill 详情页：顶部信息 / 左目录树 / 中可编辑文件 / 下方 LLM 交互调优 */
export default function SkillDetail({ skillId, onBack, onDebug }: Props) {
  const [skill, setSkill] = useState<Skill | null>(null)
  const [files, setFiles] = useState<string[]>([])
  const [selectedFile, setSelectedFile] = useState('SKILL.md')
  const [fileContent, setFileContent] = useState('')
  // 下方 LLM 交互
  const [chat, setChat] = useState<ChatMsg[]>([])
  const [chatInput, setChatInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const wsRef = useRef<WebSocket | null>(null)

  const loadFiles = () => {
    api.listSkillFiles(skillId).then(setFiles).catch((e) => message.error(String(e)))
  }

  useEffect(() => {
    api.getSkill(skillId).then(setSkill).catch((e) => message.error(String(e)))
    loadFiles()
  }, [skillId])

  useEffect(() => {
    if (selectedFile) {
      api.readSkillFile(skillId, selectedFile).then((r) => setFileContent(r.content)).catch((e) => message.error(String(e)))
    }
  }, [selectedFile, skillId])

  useEffect(() => {
    const ws = new WebSocket(`ws://${location.host}/ws/skill-debug`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data)
      if (data.type === 'token') {
        append('assistant', data.content)
      } else if (data.type === 'tool_call') {
        append('tool', data.name)
      } else if (data.type === 'confirm_request') {
        setConfirmReq(data)
      } else if (data.type === 'done') {
        setBusy(false)
        loadFiles() // 模型可能改了文件，刷新目录树
      } else if (data.type === 'error') {
        setBusy(false)
        append('error', data.message)
      }
    }
    return () => ws.close()
  }, [skillId])

  const append = (role: ChatMsg['role'], content: string) => {
    setChat((m) => {
      const last = m[m.length - 1]
      if (last && last.role === role) {
        return [...m.slice(0, -1), { ...last, content: last.content + content }]
      }
      return [...m, { role, content }]
    })
  }

  const saveFile = async () => {
    if (!selectedFile) return
    await api.writeSkillFile(skillId, selectedFile, fileContent)
    message.success('已保存')
    loadFiles()
  }

  const send = () => {
    if (!chatInput.trim()) return
    setChat((m) => [...m, { role: 'user', content: chatInput }])
    setBusy(true)
    wsRef.current?.send(JSON.stringify({ type: 'skill_instruction', skill_id: skillId, instruction: chatInput }))
    setChatInput('')
  }

  const respond = (choice: string) => {
    if (confirmReq) wsRef.current?.send(JSON.stringify({ type: 'confirm_response', id: confirmReq.id, choice }))
    setConfirmReq(null)
  }

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* 顶部 */}
      <div style={{ padding: '12px 20px', borderBottom: '1px solid rgba(128,128,128,0.12)', display: 'flex', alignItems: 'center', gap: 12 }}>
        <Button type="text" icon={<ArrowLeftOutlined />} onClick={onBack}>
          返回
        </Button>
        <div>
          <b style={{ fontSize: 16 }}>{skill?.name}</b>
          <span style={{ marginLeft: 12, fontSize: 13, opacity: 0.65 }}>{skill?.description}</span>
        </div>
        <Button type="primary" icon={<BugOutlined />} onClick={onDebug} style={{ marginLeft: 'auto' }}>
          调试
        </Button>
      </div>

      {/* 主体 */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden' }}>
        {/* 左：目录树 */}
        <div style={{ width: 240, flexShrink: 0, borderRight: '1px solid rgba(128,128,128,0.12)', overflowY: 'auto', padding: 12 }}>
          <Tree treeData={buildTree(files)} selectedKeys={[selectedFile]} onSelect={(keys) => keys[0] && setSelectedFile(String(keys[0]))} />
        </div>

        {/* 右：文件内容 + 下方 LLM 交互 */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          {/* 文件内容（可编辑） */}
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
            <div style={{ padding: '8px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid rgba(128,128,128,0.08)' }}>
              <span style={{ fontSize: 12, opacity: 0.55 }}>{selectedFile}</span>
              <Button size="small" type="primary" icon={<SaveOutlined />} onClick={saveFile}>
                保存
              </Button>
            </div>
            <Input.TextArea
              value={fileContent}
              onChange={(e) => setFileContent(e.target.value)}
              style={{ flex: 1, border: 'none', borderRadius: 0, fontFamily: 'monospace', fontSize: 13, resize: 'none' }}
            />
          </div>

          {/* 下方 LLM 交互调优 */}
          <div style={{ flex: 1, borderTop: '1px solid rgba(128,128,128,0.12)', display: 'flex', flexDirection: 'column' }}>
            <div style={{ flex: 1, overflowY: 'auto', padding: 10 }}>
              {chat.map((m, i) => (
                <div key={i} style={{ marginBottom: 6, fontSize: 13 }}>
                  {m.role === 'user' && (
                    <div style={{ fontWeight: 500 }}>
                      <span style={{ color: '#6366f1' }}>你：</span>
                      {m.content}
                    </div>
                  )}
                  {m.role === 'tool' && <span style={{ color: '#8c8c8c' }}>🛠 {m.content}</span>}
                  {m.role === 'error' && <span style={{ color: '#ff4d4f' }}>错误：{m.content}</span>}
                  {m.role === 'assistant' && <span style={{ whiteSpace: 'pre-wrap' }}>{m.content}</span>}
                </div>
              ))}
            </div>
            <div style={{ padding: 10, display: 'flex', gap: 8 }}>
              <Input value={chatInput} onChange={(e) => setChatInput(e.target.value)} onPressEnter={send} placeholder="和 LLM 交互调优 skill 文件" disabled={busy} />
              <Button type="primary" icon={<SendOutlined />} onClick={send} disabled={busy} />
            </div>
          </div>
        </div>
      </div>

      {/* 高风险确认 */}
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
