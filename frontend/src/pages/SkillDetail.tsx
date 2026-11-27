import { useEffect, useMemo, useRef, useState } from 'react'
import type { MouseEvent as ReactMouseEvent } from 'react'
import { Button, Input, Modal, Segmented, Tree, message, theme } from 'antd'
import {
  ArrowLeftOutlined,
  BugOutlined,
  CodeOutlined,
  EyeOutlined,
  FileMarkdownOutlined,
  FileTextOutlined,
  FolderOpenOutlined,
  FolderOutlined,
  SendOutlined,
} from '@ant-design/icons'
import type { DataNode } from 'antd/es/tree'
import type { ReactNode } from 'react'
import { api } from '../api'
import type { Skill } from '../api'
import CodeEditor from '../components/CodeEditor'
import Markdown from '../components/Markdown'
import ReActTimeline, { useTimelineChat } from '../components/ReActTimeline'
import { extOf, isMarkdown, isSupportedFile, SUPPORTED_EXTS } from '../utils'

interface Props {
  skillId: string
  onBack: () => void
  onDebug: () => void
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
  const [busy, setBusy] = useState(false)
  const [confirmReq, setConfirmReq] = useState<ConfirmReq | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  // 当前打开文件是否有未保存修改（有则实时刷新时不覆盖用户编辑）
  const dirtyRef = useRef(false)
  // 当前选中视图的镜像（供 WS 回调读取，避免闭包捕获过期状态）
  const viewRef = useRef({ path: 'SKILL.md', isDir: false, unsupported: false })
  // 最新内容镜像（自动保存 / 切换落盘时读取，避免闭包捕获过期内容）
  const contentRef = useRef('')
  const { turns, start, apply } = useTimelineChat()
  // 目录区宽度（可拖拽拉伸）
  const [treeWidth, setTreeWidth] = useState(240)
  const dragRef = useRef<{ startX: number; startWidth: number } | null>(null)
  // 保存状态（自动保存）
  const [saveState, setSaveState] = useState<'clean' | 'dirty' | 'saving'>('clean')
  const saveTimerRef = useRef<number | null>(null)
  // md 文件：源码 / 渲染 视图切换
  const [mdMode, setMdMode] = useState<'source' | 'render'>('source')

  const entryMap = useMemo(() => new Map(entries.map((e) => [e.path, e.is_dir])), [entries])
  const treeData = useMemo(() => buildTree(entries), [entries])

  const loadEntries = () => {
    api.listSkillFiles(skillId).then(setEntries).catch((e) => message.error(String(e)))
  }

  useEffect(() => {
    api.getSkill(skillId).then(setSkill).catch((e) => message.error(String(e)))
    loadEntries()
  }, [skillId])

  // 同步最新内容到 ref（供自动保存/切换落盘读取）
  useEffect(() => {
    contentRef.current = fileContent
  }, [fileContent])

  // 目录区拖拽拉伸
  const startDrag = (e: ReactMouseEvent) => {
    e.preventDefault()
    dragRef.current = { startX: e.clientX, startWidth: treeWidth }
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
  }

  useEffect(() => {
    const move = (e: MouseEvent) => {
      if (!dragRef.current) return
      const { startX, startWidth } = dragRef.current
      setTreeWidth(Math.max(160, Math.min(600, startWidth + (e.clientX - startX))))
    }
    const up = () => {
      dragRef.current = null
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }
    window.addEventListener('mousemove', move)
    window.addEventListener('mouseup', up)
    return () => {
      window.removeEventListener('mousemove', move)
      window.removeEventListener('mouseup', up)
    }
  }, [])

  // 选择文件/目录
  const select = (path: string) => {
    // 切换前落盘当前未保存的编辑（避免切换到新文件后丢失）
    if (saveTimerRef.current) {
      window.clearTimeout(saveTimerRef.current)
      saveTimerRef.current = null
    }
    if (dirtyRef.current && !viewRef.current.isDir && !viewRef.current.unsupported && viewRef.current.path) {
      api.writeSkillFile(skillId, viewRef.current.path, contentRef.current).catch(() => {})
    }
    dirtyRef.current = false
    setSaveState('clean')

    setSelectedPath(path)
    const isDir = entryMap.get(path) ?? false
    setSelectedIsDir(isDir)
    setUnsupported(false)
    viewRef.current = { path, isDir, unsupported: false }
    if (isDir) {
      setFileContent('')
      return
    }
    if (!isSupportedFile(path)) {
      setUnsupported(true)
      viewRef.current = { path, isDir, unsupported: true }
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

  // 实时刷新：重新拉目录树 + 重读当前打开文件（未编辑时）
  const refreshFiles = () => {
    loadEntries()
    const { path, isDir, unsupported } = viewRef.current
    if (!isDir && !unsupported && !dirtyRef.current && path) {
      api.readSkillFile(skillId, path).then((r) => {
        setFileContent(r.content)
        setSaveState('clean')
      }).catch(() => {})
    }
  }

  // 自动保存（防抖）：从 ref 读最新路径与内容，避免闭包捕获过期值
  const doSave = async () => {
    const { path, isDir, unsupported } = viewRef.current
    if (!path || isDir || unsupported) return
    setSaveState('saving')
    await api.writeSkillFile(skillId, path, contentRef.current)
    dirtyRef.current = false
    setSaveState('clean')
    loadEntries()
  }

  const scheduleSave = () => {
    dirtyRef.current = true
    setSaveState('dirty')
    if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current)
    saveTimerRef.current = window.setTimeout(() => {
      saveTimerRef.current = null
      doSave()
    }, 600)
  }

  useEffect(() => () => {
    if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current)
  }, [])

  useEffect(() => {
    const ws = new WebSocket(`ws://${location.host}/ws/skill-debug`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data)
      if (data.type === 'confirm_request') {
        setConfirmReq(data)
      } else {
        apply(data)
        // 工具执行后 / 结束时，实时刷新资源包文件展示
        if (data.type === 'observation' || data.type === 'done') refreshFiles()
        if (data.type === 'done' || data.type === 'error') setBusy(false)
      }
    }
    return () => ws.close()
  }, [skillId])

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
        {/* 左：目录树（可拖拽拉伸） */}
        <div style={{ width: treeWidth, flexShrink: 0, overflowY: 'auto', padding: 12 }}>
          <Tree
            showIcon
            className="skill-tree"
            treeData={treeData}
            selectedKeys={[selectedPath]}
            onSelect={(keys) => keys[0] && select(String(keys[0]))}
            icon={(props) => (props.isLeaf ? fileIcon(String(props.title)) : props.expanded ? <FolderOpenOutlined /> : <FolderOutlined />)}
            styles={{
              item: { lineHeight: '22px' },
              itemSwitcher: { width: 14, margin: 0, lineHeight: '22px', textAlign: 'center' },
              itemIcon: { width: 'auto', height: 'auto', margin: '0 4px 0 0', flexShrink: 0, display: 'inline-flex', alignItems: 'center' },
              itemTitle: { flex: 1, minWidth: 0, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' },
            }}
          />
        </div>

        {/* 拖拽分隔条 */}
        <div
          onMouseDown={startDrag}
          onMouseEnter={(e) => ((e.currentTarget as HTMLElement).style.background = 'rgba(128,128,128,0.25)')}
          onMouseLeave={(e) => ((e.currentTarget as HTMLElement).style.background = 'transparent')}
          style={{
            width: 4,
            flexShrink: 0,
            cursor: 'col-resize',
            background: 'transparent',
            transition: 'background 0.2s',
          }}
        />

        {/* 右：文件内容 + 下方 LLM 交互 */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
          {/* 文件内容 */}
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minHeight: 0 }}>
            <div style={{ padding: '8px 16px', display: 'flex', alignItems: 'center', gap: 12, borderBottom: '1px solid rgba(128,128,128,0.08)' }}>
              <span style={{ fontSize: 12, opacity: 0.55 }}>{selectedPath}</span>
              <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 12 }}>
                {!selectedIsDir && !unsupported && isMarkdown(selectedPath) && (
                  <Segmented
                    size="small"
                    value={mdMode}
                    onChange={(v) => setMdMode(v as 'source' | 'render')}
                    options={[
                      { value: 'source', icon: <CodeOutlined />, title: '源码' },
                      { value: 'render', icon: <EyeOutlined />, title: '渲染' },
                    ]}
                  />
                )}
                {!selectedIsDir && !unsupported && (
                  <span style={{ fontSize: 12, color: saveState === 'clean' ? token.colorSuccess : token.colorTextTertiary }}>
                    {saveState === 'clean' ? '已保存' : saveState === 'saving' ? '保存中…' : '未保存'}
                  </span>
                )}
              </div>
            </div>
            {selectedIsDir ? (
              <div style={{ padding: 40, textAlign: 'center', opacity: 0.45 }}>目录</div>
            ) : unsupported ? (
              <div style={{ padding: 40, textAlign: 'center' }}>
                <div style={{ opacity: 0.6, marginBottom: 8 }}>不支持该类型文件</div>
                <div style={{ fontSize: 12, opacity: 0.45 }}>支持类型：{SUPPORTED_EXTS.join('、')}</div>
              </div>
            ) : (
              <div
                style={{
                  flex: 1,
                  minHeight: 0,
                  margin: 12,
                  border: `1px solid ${token.colorBorderSecondary}`,
                  borderRadius: 10,
                  overflow: 'hidden',
                  display: 'flex',
                }}
              >
                {isMarkdown(selectedPath) && mdMode === 'render' ? (
                  <div style={{ flex: 1, overflowY: 'auto', padding: '12px 16px' }}>
                    <Markdown>{fileContent}</Markdown>
                  </div>
                ) : (
                  <CodeEditor
                    value={fileContent}
                    language={extOf(selectedPath)}
                    onChange={(v) => {
                      setFileContent(v)
                      contentRef.current = v
                      scheduleSave()
                    }}
                  />
                )}
              </div>
            )}
          </div>

          {/* 下方 LLM 交互调优 */}
          <div style={{ flex: 1, borderTop: '1px solid rgba(128,128,128,0.12)', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
            <div style={{ flex: 1, overflowY: 'auto', padding: 12, minHeight: 0 }}>
              {turns.map((turn, i) => (
                <div key={i} style={{ marginBottom: 10 }}>
                  <div style={{ textAlign: 'right', marginBottom: 6 }}>
                    <span
                      style={{
                        display: 'inline-block',
                        padding: '6px 12px',
                        borderRadius: 10,
                        background: '#6366f1',
                        color: '#fff',
                        whiteSpace: 'pre-wrap',
                        maxWidth: '80%',
                        textAlign: 'left',
                      }}
                    >
                      {turn.user}
                    </span>
                  </div>
                  <ReActTimeline timeline={turn.timeline} />
                </div>
              ))}
            </div>
            <ChatInput busy={busy} onSend={(text) => {
              start(text)
              setBusy(true)
              wsRef.current?.send(JSON.stringify({ type: 'skill_instruction', skill_id: skillId, instruction: text }))
            }} />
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

/** 调优交互输入框（受控） */
function ChatInput({ busy, onSend }: { busy: boolean; onSend: (text: string) => void }) {
  const [value, setValue] = useState('')
  const send = () => {
    if (!value.trim()) return
    onSend(value)
    setValue('')
  }
  return (
    <div style={{ padding: 10, display: 'flex', gap: 8 }}>
      <Input value={value} onChange={(e) => setValue(e.target.value)} onPressEnter={send} placeholder="和 LLM 交互调优 skill 文件" disabled={busy} />
      <Button type="primary" icon={<SendOutlined />} onClick={send} disabled={busy} />
    </div>
  )
}
