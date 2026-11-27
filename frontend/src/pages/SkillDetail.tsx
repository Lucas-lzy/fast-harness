import { useEffect, useMemo, useRef, useState } from 'react'
import { Button, Input, Modal, Tree, message, theme } from 'antd'
import {
  ArrowLeftOutlined,
  BugOutlined,
  CodeOutlined,
  FileMarkdownOutlined,
  FileTextOutlined,
  FolderOpenOutlined,
  FolderOutlined,
  SaveOutlined,
  SendOutlined,
} from '@ant-design/icons'
import type { DataNode } from 'antd/es/tree'
import type { ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import { api } from '../api'
import type { Skill } from '../api'
import { describeTool, isSupportedFile, SUPPORTED_EXTS } from '../utils'

interface Props {
  skillId: string
  onBack: () => void
  onDebug: () => void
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

interface FileEntry {
  path: string
  is_dir: boolean
}

const OPTION_LABELS: Record<string, string> = {
  allow_once: '仅本次允许',
  allow_session: '本次会话不再询问',
  allow_permanent: '永久允许',
  deny: '拒绝',
}

/** 按文件名返回文件图标（目录用文件夹图标，文件按扩展名区分） */
function fileIcon(name: string): ReactNode {
  const ext = name.split('.').pop()?.toLowerCase() ?? ''
  if (ext === 'md') return <FileMarkdownOutlined />
  if (['py', 'js', 'ts', 'jsx', 'tsx', 'sh', 'bat', 'html', 'css'].includes(ext)) return <CodeOutlined />
  return <FileTextOutlined />
}

/** 文件+目录列表 -> 树结构（目录永远 isLeaf:false，即使空目录也显示为文件夹） */
function buildTree(entries: FileEntry[]): DataNode[] {
  const root: DataNode[] = []
  const map = new Map<string, DataNode>()
  for (const e of entries) {
    const parts = e.path.split('/')
    let parent = root
    let prefix = ''
    for (let i = 0; i < parts.length; i++) {
      prefix = prefix ? `${prefix}/${parts[i]}` : parts[i]
      // 中间段必为目录；末段按 is_dir 判定
      const isDir = i < parts.length - 1 ? true : e.is_dir
      if (!map.has(prefix)) {
        const node: DataNode = { key: prefix, title: parts[i], isLeaf: !isDir }
        if (isDir) node.children = []
        map.set(prefix, node)
        parent.push(node)
      }
      const node = map.get(prefix)!
      parent = isDir ? (node.children as DataNode[]) : parent
    }
  }
  return root
}

/** skill 详情页：顶部信息 / 左目录树(含空目录) / 中可编辑文件 / 下方 LLM 交互调优 */
export default function SkillDetail({ skillId, onBack, onDebug }: Props) {
  const { token } = theme.useToken()
  const [skill, setSkill] = useState<Skill | null>(null)
  const [entries, setEntries] = useState<FileEntry[]>([])
  const [selectedPath, setSelectedPath] = useState('SKILL.md')
  const [selectedIsDir, setSelectedIsDir] = useState(false)
  const [fileContent, setFileContent] = useState('')
  const [unsupported, setUnsupported] = useState(false)
  // 下方 LLM 交互
  const [chat, setChat] = useState<ChatMsg[]>([])
  const [chatInput, setChatInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [currentTool, setCurrentTool] = useState('')
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const wsRef = useRef<WebSocket | null>(null)

  const entryMap = useMemo(() => new Map(entries.map((e) => [e.path, e.is_dir])), [entries])
  const treeData = useMemo(() => buildTree(entries), [entries])

  const loadEntries = () => {
    api.listSkillFiles(skillId).then(setEntries).catch((e) => message.error(String(e)))
  }

  useEffect(() => {
    api.getSkill(skillId).then(setSkill).catch((e) => message.error(String(e)))
    loadEntries()
  }, [skillId])

  // 选择文件/目录
  const select = (path: string) => {
    setSelectedPath(path)
    const isDir = entryMap.get(path) ?? false
    setSelectedIsDir(isDir)
    setUnsupported(false)
    if (isDir) {
      setFileContent('')
      return
    }
    if (!isSupportedFile(path)) {
      setUnsupported(true)
      setFileContent('')
      return
    }
    api.readSkillFile(skillId, path).then((r) => setFileContent(r.content)).catch((e) => message.error(String(e)))
  }

  // 首次加载后自动打开 SKILL.md
  useEffect(() => {
    if (entries.length > 0 && selectedPath === 'SKILL.md' && fileContent === '') {
      select('SKILL.md')
    }
  }, [entries])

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
        loadEntries() // 模型可能改了文件，刷新目录树
      } else if (data.type === 'error') {
        setBusy(false)
        setCurrentTool('')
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
    if (!selectedPath || selectedIsDir || unsupported) return
    await api.writeSkillFile(skillId, selectedPath, fileContent)
    message.success('已保存')
    loadEntries()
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
          <Tree
            showIcon
            treeData={treeData}
            selectedKeys={[selectedPath]}
            onSelect={(keys) => keys[0] && select(String(keys[0]))}
            icon={(props) => (props.isLeaf ? fileIcon(String(props.title)) : props.expanded ? <FolderOpenOutlined /> : <FolderOutlined />)}
          />
        </div>

        {/* 右：文件内容 + 下方 LLM 交互 */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
          {/* 文件内容 */}
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minHeight: 0 }}>
            <div style={{ padding: '8px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid rgba(128,128,128,0.08)' }}>
              <span style={{ fontSize: 12, opacity: 0.55 }}>{selectedPath}</span>
              {!selectedIsDir && !unsupported && (
                <Button size="small" type="primary" icon={<SaveOutlined />} onClick={saveFile}>
                  保存
                </Button>
              )}
            </div>
            {selectedIsDir ? (
              <div style={{ padding: 40, textAlign: 'center', opacity: 0.45 }}>目录</div>
            ) : unsupported ? (
              <div style={{ padding: 40, textAlign: 'center' }}>
                <div style={{ opacity: 0.6, marginBottom: 8 }}>不支持该类型文件</div>
                <div style={{ fontSize: 12, opacity: 0.45 }}>支持类型：{SUPPORTED_EXTS.join('、')}</div>
              </div>
            ) : (
              <textarea
                value={fileContent}
                onChange={(e) => setFileContent(e.target.value)}
                spellCheck={false}
                style={{
                  flex: 1,
                  minHeight: 0,
                  border: 'none',
                  outline: 'none',
                  resize: 'none',
                  fontFamily: 'Consolas, "Courier New", monospace',
                  fontSize: 13,
                  lineHeight: 1.6,
                  padding: 12,
                  background: token.colorBgContainer,
                  color: token.colorText,
                }}
              />
            )}
          </div>

          {/* 下方 LLM 交互调优 */}
          <div style={{ flex: 1, borderTop: '1px solid rgba(128,128,128,0.12)', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
            <div style={{ flex: 1, overflowY: 'auto', padding: 12, minHeight: 0 }}>
              {chat.map((m, i) => {
                const isLastAssistant = m.role === 'assistant' && i === chat.length - 1
                return (
                  <div key={i} style={{ marginBottom: 10 }}>
                    {isLastAssistant && currentTool && (
                      <div style={{ fontSize: 12, color: token.colorPrimary, marginBottom: 6 }}>
                        ⚙ 正在执行：{currentTool}
                      </div>
                    )}
                    {m.role === 'user' && (
                      <div style={{ textAlign: 'right', marginBottom: 6 }}>
                        <span style={{ display: 'inline-block', padding: '6px 12px', borderRadius: 10, background: '#6366f1', color: '#fff', whiteSpace: 'pre-wrap', maxWidth: '80%', textAlign: 'left' }}>
                          {m.content}
                        </span>
                      </div>
                    )}
                    {m.role === 'assistant' && (
                      <div style={{ lineHeight: 1.7 }}>
                        <ReactMarkdown>{m.content}</ReactMarkdown>
                      </div>
                    )}
                    {m.role === 'error' && <div style={{ color: '#ff4d4f', whiteSpace: 'pre-wrap' }}>错误：{m.content}</div>}
                  </div>
                )
              })}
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
