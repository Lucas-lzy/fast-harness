import { useEffect, useRef, useState } from 'react'
import { Button, Input, Tag, Tree, message } from 'antd'
import { ArrowLeftOutlined, ThunderboltOutlined } from '@ant-design/icons'
import type { DataNode } from 'antd/es/tree'
import { api } from '../api'
import type { Skill } from '../api'

interface Props {
  skillId: string
  onBack: () => void
}

interface ChatMsg {
  role: 'user' | 'assistant' | 'tool' | 'error'
  content: string
}

/** 文件路径列表 -> 树结构 */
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

/** skill 详情页：三块布局（顶部信息 / 左目录树 / 右文件内容 + 调试窗口） */
export default function SkillDetail({ skillId, onBack }: Props) {
  const [skill, setSkill] = useState<Skill | null>(null)
  const [files, setFiles] = useState<string[]>([])
  const [selectedFile, setSelectedFile] = useState('instructions.md')
  const [fileContent, setFileContent] = useState('')
  const [generating, setGenerating] = useState(false)
  // 调试聊天
  const [chat, setChat] = useState<ChatMsg[]>([])
  const [chatInput, setChatInput] = useState('')
  const [busy, setBusy] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)

  const loadSkill = async () => {
    const s = await api.getSkill(skillId)
    setSkill(s)
  }

  const loadFiles = async () => {
    setFiles(await api.listSkillFiles(skillId))
  }

  useEffect(() => {
    loadSkill()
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
        appendChat('assistant', data.content)
      } else if (data.type === 'tool_call') {
        appendChat('tool', `调用工具：${data.name}`)
      } else if (data.type === 'done') {
        setBusy(false)
      } else if (data.type === 'error') {
        setBusy(false)
        appendChat('error', data.message)
      }
    }
    return () => ws.close()
  }, [])

  const appendChat = (role: ChatMsg['role'], content: string) => {
    setChat((m) => {
      const last = m[m.length - 1]
      if (last && last.role === role) {
        return [...m.slice(0, -1), { ...last, content: last.content + content }]
      }
      return [...m, { role, content }]
    })
  }

  const generate = async () => {
    if (!skill) return
    setGenerating(true)
    try {
      const r = await api.generateSkill(skill.name, skill.description)
      const updated = { ...skill, instructions: r.instructions }
      await api.updateSkill(updated)
      setSkill(updated)
      if (selectedFile === 'instructions.md') setFileContent(r.instructions)
      message.success('指令已生成')
    } catch (e) {
      message.error(String(e))
    } finally {
      setGenerating(false)
    }
  }

  const sendDebug = () => {
    if (!chatInput.trim()) return
    setChat((m) => [...m, { role: 'user', content: chatInput }])
    setBusy(true)
    wsRef.current?.send(JSON.stringify({ type: 'skill_instruction', skill_id: skillId, instruction: chatInput }))
    setChatInput('')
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
        <Button type="primary" icon={<ThunderboltOutlined />} loading={generating} onClick={generate} style={{ marginLeft: 'auto' }}>
          生成指令
        </Button>
      </div>

      {/* 主体 */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden' }}>
        {/* 左：目录树 */}
        <div style={{ width: 240, flexShrink: 0, borderRight: '1px solid rgba(128,128,128,0.12)', overflowY: 'auto', padding: 12 }}>
          <Tree treeData={buildTree(files)} selectedKeys={[selectedFile]} onSelect={(keys) => keys[0] && setSelectedFile(String(keys[0]))} />
        </div>

        {/* 右：文件内容 + 调试 */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          <div style={{ flex: 1, overflowY: 'auto', padding: 16 }}>
            <div style={{ fontSize: 12, opacity: 0.5, marginBottom: 8 }}>{selectedFile}</div>
            <pre style={{ fontFamily: 'monospace', fontSize: 13, whiteSpace: 'pre-wrap', wordBreak: 'break-word', margin: 0 }}>{fileContent || '（空）'}</pre>
          </div>

          {/* 调试窗口 */}
          <div style={{ height: 220, borderTop: '1px solid rgba(128,128,128,0.12)', display: 'flex', flexDirection: 'column' }}>
            <div style={{ flex: 1, overflowY: 'auto', padding: 12 }}>
              {chat.map((m, i) => (
                <div key={i} style={{ marginBottom: 8 }}>
                  {m.role === 'user' && <b>你：</b>}
                  {m.role === 'tool' && <Tag color="blue">工具</Tag>}
                  {m.role === 'error' && <Tag color="red">错误</Tag>}
                  <span style={{ whiteSpace: 'pre-wrap', color: m.role === 'tool' ? '#999' : undefined }}>{m.content}</span>
                </div>
              ))}
            </div>
            <div style={{ padding: 12, display: 'flex', gap: 8 }}>
              <Input value={chatInput} onChange={(e) => setChatInput(e.target.value)} onPressEnter={sendDebug} placeholder="输入调试指令，让模型修改文件" disabled={busy} />
              <Button type="primary" onClick={sendDebug} disabled={busy}>
                调试
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
