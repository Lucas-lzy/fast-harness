import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Button, Input, Popconfirm, Spin, Tooltip, message, theme } from 'antd'
import {
  ApiOutlined,
  ArrowLeftOutlined,
  CheckOutlined,
  CodeOutlined,
  DeleteOutlined,
  DownOutlined,
  EyeOutlined,
  FileMarkdownOutlined,
  PlusOutlined,
  ThunderboltOutlined,
  UpOutlined,
} from '@ant-design/icons'
import { api } from '../api'
import type { LeadAgent, Skill } from '../api'
import CodeEditor from '../components/CodeEditor'
import Markdown from '../components/Markdown'

interface Props {
  /** 编辑目标 id；空字符串 = 新建 */
  agentId: string
  onBack: () => void
}

/** 配置文件清单：key（LeadAgent 字段）-> 文件名 + 说明 */
const MD_FILES = [
  { key: 'agent_md', file: 'AGENT.md', desc: '系统提示词' },
  { key: 'soul_md', file: 'SOUL.md', desc: '角色画像' },
  { key: 'profile_md', file: 'PROFILE.md', desc: '用户画像' },
  { key: 'memory_md', file: 'MEMORY.md', desc: '长期记忆' },
] as const
type MdKey = (typeof MD_FILES)[number]['key']

/** 规范化路径（统一分隔符、去末尾斜杠、折叠大小写）用于包含判断 */
function normPath(p: string): string {
  return p.replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
}

/** child 是否等于 parent 或在其子目录内 */
function isInside(child: string, parent: string): boolean {
  const c = normPath(child)
  const p = normPath(parent)
  return c === p || c.startsWith(p + '/')
}

/** 空智能体（新建态） */
const EMPTY_AGENT: LeadAgent = {
  id: '',
  name: '',
  description: '',
  workspace: '',
  authorized_dirs: [],
  model_group_id: '',
  enabled_skill_ids: [],
  authorized_mcp_tools: [],
  agent_md: '',
  soul_md: '',
  profile_md: '',
  memory_md: '',
  updated_at: '',
  is_builtin: false,
}

/** 区块容器：标题（可带右侧统计）+ 圆角矩形边框 */
function Section({ title, extra, children }: { title: string; extra?: ReactNode; children: ReactNode }) {
  return (
    <div style={{ marginBottom: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', marginBottom: 10 }}>
        <h4 style={{ margin: 0 }}>{title}</h4>
        {extra && <span style={{ marginLeft: 12, fontSize: 12, opacity: 0.6 }}>{extra}</span>}
      </div>
      <div style={{ border: '1px solid rgba(128,128,128,0.16)', borderRadius: 12, padding: 16 }}>{children}</div>
    </div>
  )
}

/** 智能体编辑页：四块配置区域（基本信息 / 配置文件 / 关联技能 / 关联工具） */
export default function AgentEdit({ agentId, onBack }: Props) {
  const { token } = theme.useToken()
  const isNew = agentId === ''
  const [agent, setAgent] = useState<LeadAgent | null>(null)
  const [skills, setSkills] = useState<Skill[]>([])
  const [mcpGroups, setMcpGroups] = useState<{ serverName: string; tools: { value: string; label: string; description: string }[] }[]>([])
  const [loadingTools, setLoadingTools] = useState(false)
  const [saving, setSaving] = useState(false)

  // 配置文件：每个文件的展开/收起（默认收起）与 预览/编辑（默认编辑）状态
  const [expanded, setExpanded] = useState<Record<MdKey, boolean>>({ agent_md: false, soul_md: false, profile_md: false, memory_md: false })
  const [preview, setPreview] = useState<Record<MdKey, boolean>>({ agent_md: false, soul_md: false, profile_md: false, memory_md: false })

  // 应用 agents 目录真实绝对路径（新建态工作空间展示用）
  const [agentsDir, setAgentsDir] = useState('')

  useEffect(() => {
    api.listSkills().then(setSkills).catch(() => setSkills([]))
    api.getSystemPaths().then((p) => setAgentsDir(p.agents_dir)).catch(() => {})

    // 聚合所有「已启用」MCP server 的工具（按 server 分组；单个 server 连接失败则跳过）
    setLoadingTools(true)
    api
      .listMcpServers()
      .then(async (servers) => {
        const groups = await Promise.all(
          servers
            .filter((s) => s.enabled)
            .map(async (s) => {
              try {
                const tools = await api.listMcpTools(s.id)
                return { serverName: s.name, tools: tools.map((t) => ({ value: t.name, label: t.name, description: t.description || '' })) }
              } catch {
                return { serverName: s.name, tools: [] }
              }
            }),
        )
        setMcpGroups(groups.filter((g) => g.tools.length > 0))
      })
      .catch(() => setMcpGroups([]))
      .finally(() => setLoadingTools(false))

    if (isNew) {
      setAgent({ ...EMPTY_AGENT })
    } else {
      api.getLeadAgent(agentId).then(setAgent).catch((e) => message.error(String(e)))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentId])

  const save = async () => {
    if (!agent) return
    if (!agent.name.trim()) return message.error('请填写智能体名称')
    setSaving(true)
    try {
      if (isNew) await api.createLeadAgent(agent)
      else await api.updateLeadAgent(agent)
      message.success('已保存')
      onBack()
    } catch (e) {
      message.error(String(e))
    } finally {
      setSaving(false)
    }
  }

  if (!agent) {
    return <div style={{ padding: 60, textAlign: 'center' }}><Spin /></div>
  }

  const toggleExpand = (k: MdKey) => setExpanded((prev) => ({ ...prev, [k]: !prev[k] }))
  const togglePreview = (k: MdKey) => setPreview((prev) => ({ ...prev, [k]: !prev[k] }))

  const toggleSkill = (id: string) =>
    setAgent((a) =>
      a ? { ...a, enabled_skill_ids: a.enabled_skill_ids.includes(id) ? a.enabled_skill_ids.filter((x) => x !== id) : [...a.enabled_skill_ids, id] } : a,
    )

  const toggleTool = (name: string) =>
    setAgent((a) =>
      a
        ? {
            ...a,
            authorized_mcp_tools: a.authorized_mcp_tools.includes(name)
              ? a.authorized_mcp_tools.filter((x) => x !== name)
              : [...a.authorized_mcp_tools, name],
          }
        : a,
    )

  const removeDir = (i: number) => setAgent((a) => (a ? { ...a, authorized_dirs: a.authorized_dirs.filter((_, idx) => idx !== i) } : a))

  const addDir = async () => {
    try {
      const { path } = await api.selectDirectory()
      if (!path) return
      setAgent((a) => {
        if (!a) return a
        // 去冗余：与已有目录存在包含关系时只保留最简集合
        const result: string[] = []
        for (const d of [...a.authorized_dirs, path]) {
          if (result.some((r) => isInside(d, r))) continue
          for (let i = result.length - 1; i >= 0; i--) {
            if (isInside(result[i], d)) result.splice(i, 1)
          }
          result.push(d)
        }
        return { ...a, authorized_dirs: result }
      })
    } catch (e) {
      message.error(String(e))
    }
  }

  const clearDirs = () => setAgent((a) => (a ? { ...a, authorized_dirs: [] } : a))

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* 顶部：返回 + 标题 + 保存 */}
      <div style={{ padding: '12px 20px', borderBottom: '1px solid rgba(128,128,128,0.12)', display: 'flex', alignItems: 'center', gap: 12, flexShrink: 0 }}>
        <Button type="text" icon={<ArrowLeftOutlined />} onClick={onBack}>
          返回
        </Button>
        <b style={{ fontSize: 16 }}>{isNew ? '新建智能体' : '编辑智能体'}</b>
        <Button type="primary" loading={saving} onClick={save} style={{ marginLeft: 'auto' }}>
          保存
        </Button>
      </div>

      {/* 主体：四块区域纵向滚动 */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 20 }}>
        {/* 基本信息 */}
        <Section title="基本信息">
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 12 }}>
            <div style={{ flex: 1, minWidth: 220 }}>
              <label style={{ fontSize: 12 }}>智能体名称</label>
              <Input value={agent.name} onChange={(e) => setAgent({ ...agent, name: e.target.value })} placeholder="必填" disabled={agent.is_builtin} style={{ marginTop: 4 }} />
            </div>
            <div style={{ flex: 1, minWidth: 220 }}>
              <label style={{ fontSize: 12 }}>一句话描述</label>
              <Input value={agent.description} onChange={(e) => setAgent({ ...agent, description: e.target.value })} placeholder="这个智能体是做什么的" disabled={agent.is_builtin} style={{ marginTop: 4 }} />
            </div>
          </div>

          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'stretch' }}>
            {/* 工作空间目录卡片 */}
            <div style={{ flex: 1, minWidth: 300, border: `1px solid ${token.colorBorderSecondary}`, borderRadius: 10, padding: 12 }}>
              <div style={{ fontSize: 12, opacity: 0.6 }}>工作空间目录</div>
              <div style={{ marginTop: 6, border: '1px solid rgba(128,128,128,0.14)', borderRadius: 8, padding: '6px 10px', fontSize: 12, wordBreak: 'break-all', opacity: 0.85, minHeight: 30 }}>
                {agent.workspace || agentsDir || '保存后自动生成'}
              </div>
              <div style={{ marginTop: 10, display: 'flex', gap: 14, flexWrap: 'wrap' }}>
                {MD_FILES.map((f) => (
                  <div key={f.key} style={{ fontSize: 11, opacity: 0.7, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <FileMarkdownOutlined />
                    {f.file}
                  </div>
                ))}
              </div>
            </div>

            {/* 授权目录卡片 */}
            <div style={{ flex: 1, minWidth: 300, border: `1px solid ${token.colorBorderSecondary}`, borderRadius: 10, padding: 12 }}>
              <div style={{ fontSize: 12, opacity: 0.6 }}>授权目录</div>
              <div style={{ marginTop: 6, maxHeight: 102, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 6 }}>
                {agent.authorized_dirs.length === 0 ? (
                  <div style={{ fontSize: 11, opacity: 0.4, padding: '6px 0' }}>暂无授权目录</div>
                ) : (
                  agent.authorized_dirs.map((dir, i) => (
                    <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 6, height: 30 }}>
                      <Tooltip title={dir}>
                        <div style={{ flex: 1, minWidth: 0, height: '100%', display: 'flex', alignItems: 'center', border: '1px solid rgba(128,128,128,0.14)', borderRadius: 8, padding: '0 10px', fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{dir}</div>
                      </Tooltip>
                      <Button size="small" type="text" danger icon={<DeleteOutlined />} onClick={() => removeDir(i)} />
                    </div>
                  ))
                )}
              </div>
              <div style={{ marginTop: 10, display: 'flex', gap: 8 }}>
                <Button size="small" icon={<PlusOutlined />} onClick={addDir}>
                  追加目录
                </Button>
                <Popconfirm title="清空全部授权目录？" okText="清空" onConfirm={clearDirs}>
                  <Button size="small">全部清除</Button>
                </Popconfirm>
              </div>
            </div>
          </div>
        </Section>

        {/* 配置文件 */}
        <Section title="配置文件">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {MD_FILES.map((f) => {
              const isExpanded = expanded[f.key]
              const isPreview = agent.is_builtin || preview[f.key]
              return (
                <div key={f.key} style={{ alignSelf: 'start', border: `1px solid ${token.colorBorderSecondary}`, borderRadius: 10, overflow: 'hidden' }}>
                  {/* 上部：文件名 + 预览/编辑切换 + 展开/收起 */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 12px', borderBottom: isExpanded ? `1px solid ${token.colorBorderSecondary}` : 'none' }}>
                    <FileMarkdownOutlined />
                    <b style={{ fontSize: 13 }}>{f.file}</b>
                    <span style={{ fontSize: 11, opacity: 0.5 }}>{f.desc}</span>
                    <div style={{ marginLeft: 'auto', display: 'flex', gap: 2 }}>
                      {!agent.is_builtin && (
                        <Tooltip title={isPreview ? '编辑' : '预览'}>
                          <Button size="small" type="text" icon={isPreview ? <CodeOutlined /> : <EyeOutlined />} onClick={() => togglePreview(f.key)} />
                        </Tooltip>
                      )}
                      <Tooltip title={isExpanded ? '收起' : '展开'}>
                        <Button size="small" type="text" icon={isExpanded ? <UpOutlined /> : <DownOutlined />} onClick={() => toggleExpand(f.key)} />
                      </Tooltip>
                    </div>
                  </div>
                  {/* 下部：md 内容（收起时展示一部分，展开时展示更多） */}
                  {isPreview ? (
                    <div style={{ height: isExpanded ? 320 : 100, overflowY: isExpanded ? 'auto' : 'hidden', padding: '12px 16px' }}>
                      <Markdown>{agent[f.key]}</Markdown>
                    </div>
                  ) : (
                    <div style={{ height: isExpanded ? 320 : 100, display: 'flex' }}>
                      <CodeEditor value={agent[f.key]} language="md" onChange={(v) => setAgent({ ...agent, [f.key]: v })} />
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </Section>

        {/* 关联技能 */}
        <Section title="关联技能" extra={`${agent.enabled_skill_ids.length}/${skills.length} 已选`}>
          {skills.length === 0 ? (
            <div style={{ fontSize: 12, opacity: 0.5 }}>暂无 skill，请先在技能管理页创建</div>
          ) : (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {skills.map((s) => {
                const selected = agent.enabled_skill_ids.includes(s.id)
                return (
                  <Tooltip key={s.id} title={s.description}>
                    <Button
                      size="small"
                      type={selected ? 'primary' : 'default'}
                      icon={selected ? <CheckOutlined /> : <ThunderboltOutlined />}
                      onClick={() => toggleSkill(s.id)}
                    >
                      {s.name}
                    </Button>
                  </Tooltip>
                )
              })}
            </div>
          )}
        </Section>

        {/* 关联工具 */}
        <Section title="关联工具" extra={`${agent.authorized_mcp_tools.length}/${mcpGroups.reduce((n, g) => n + g.tools.length, 0)} 已选`}>
          {loadingTools ? (
            <div style={{ fontSize: 12, opacity: 0.5 }}>正在加载 MCP 工具…</div>
          ) : mcpGroups.length === 0 ? (
            <div style={{ fontSize: 12, opacity: 0.5 }}>暂无已启用的 MCP server，或连接失败</div>
          ) : (
            mcpGroups.map((g) => (
              <div key={g.serverName} style={{ marginBottom: 12 }}>
                <div style={{ fontSize: 12, opacity: 0.6, marginBottom: 6 }}>{g.serverName}</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {g.tools.map((t) => {
                    const selected = agent.authorized_mcp_tools.includes(t.value)
                    return (
                      <Tooltip key={t.value} title={t.description || t.label}>
                        <Button
                          size="small"
                          type={selected ? 'primary' : 'default'}
                          icon={selected ? <CheckOutlined /> : <ApiOutlined />}
                          onClick={() => toggleTool(t.value)}
                        >
                          {t.label}
                        </Button>
                      </Tooltip>
                    )
                  })}
                </div>
              </div>
            ))
          )}
        </Section>
      </div>
    </div>
  )
}
