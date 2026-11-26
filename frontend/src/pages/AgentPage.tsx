import { useEffect, useState } from 'react'
import { Button, Card, Drawer, Empty, Input, Select, Tabs, Tag, message } from 'antd'
import { DeleteOutlined, EditOutlined, PlusOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { LeadAgent, Skill, MCPServer } from '../api'
import PageContainer from '../components/PageContainer'
import TableActions from '../components/TableActions'

/** 智能体管理：卡片展示 + 抽屉编辑器（基础信息/配置文件/关联技能/关联工具） */
export default function AgentPage() {
  const [agents, setAgents] = useState<LeadAgent[]>([])
  const [skills, setSkills] = useState<Skill[]>([])
  const [mcpServers, setMcpServers] = useState<MCPServer[]>([])
  const [editorOpen, setEditorOpen] = useState(false)
  const [isNew, setIsNew] = useState(false)
  const [current, setCurrent] = useState<LeadAgent | null>(null)

  const load = () => {
    api.listLeadAgents().then(setAgents).catch((e) => message.error(String(e)))
  }
  useEffect(() => {
    load()
    api.listSkills().then(setSkills).catch(() => setSkills([]))
    api.listMcpServers().then(setMcpServers).catch(() => setMcpServers([]))
  }, [])

  const openNew = () => {
    setCurrent({
      id: '', name: '', description: '', workspace: '', authorized_dirs: [], model_group_id: '',
      enabled_skill_ids: [], authorized_mcp_tools: [], agent_md: '', soul_md: '', profile_md: '', memory_md: '',
    })
    setIsNew(true)
    setEditorOpen(true)
  }

  const openEdit = async (a: LeadAgent) => {
    setCurrent(await api.getLeadAgent(a.id))
    setIsNew(false)
    setEditorOpen(true)
  }

  const save = async () => {
    if (!current) return
    if (!current.name.trim()) return message.error('请填写名称')
    if (isNew) {
      await api.createLeadAgent(current)
    } else {
      await api.updateLeadAgent(current)
    }
    message.success('已保存')
    setEditorOpen(false)
    load()
  }

  const del = async (id: string) => {
    await api.deleteLeadAgent(id)
    load()
  }

  return (
    <PageContainer
      extra={
        <Button type="primary" icon={<PlusOutlined />} onClick={openNew}>
          新建智能体
        </Button>
      }
    >
      {agents.length === 0 ? (
        <Empty description="还没有智能体，先创建一个吧" style={{ padding: '80px 0', border: '1px dashed rgba(128,128,128,0.2)', borderRadius: 12 }}>
          <Button type="primary" icon={<PlusOutlined />} onClick={openNew}>
            新建智能体
          </Button>
        </Empty>
      ) : (
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 16 }}>
        {agents.map((a) => (
          <Card key={a.id} size="small" style={{ borderRadius: 12 }}>
            <Tag color="green" style={{ marginBottom: 4 }}>智能体</Tag>
            <div style={{ fontWeight: 600 }}>{a.name}</div>
            <div style={{ fontSize: 13, opacity: 0.65, marginTop: 6, minHeight: 40 }}>{a.description || '（无描述）'}</div>
            <div style={{ marginTop: 12, display: 'flex', justifyContent: 'flex-end' }}>
              <TableActions
                actions={[
                  { key: 'edit', icon: <EditOutlined />, label: '编辑', onClick: () => openEdit(a) },
                  { key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true, onClick: () => del(a.id) },
                ]}
              />
            </div>
          </Card>
        ))}
      </div>
      )}

      <Drawer
        open={editorOpen}
        title={isNew ? '新建智能体' : '编辑智能体'}
        width={720}
        onClose={() => setEditorOpen(false)}
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
            <Button onClick={() => setEditorOpen(false)}>取消</Button>
            <Button type="primary" onClick={save}>
              保存
            </Button>
          </div>
        }
      >
        {current && (
          <Tabs
            items={[
              {
                key: 'basic',
                label: '基础信息',
                children: (
                  <div>
                    <label>智能体名称</label>
                    <Input value={current.name} onChange={(e) => setCurrent({ ...current, name: e.target.value })} style={{ marginTop: 6, marginBottom: 12 }} />
                    <label>一句话描述</label>
                    <Input value={current.description} onChange={(e) => setCurrent({ ...current, description: e.target.value })} style={{ marginTop: 6, marginBottom: 12 }} />
                    <label>工作空间目录</label>
                    <Input value={current.workspace} disabled style={{ marginTop: 6, marginBottom: 12 }} />
                    <label>授权目录（每行一个）</label>
                    <Input.TextArea
                      rows={4}
                      value={current.authorized_dirs.join('\n')}
                      onChange={(e) => setCurrent({ ...current, authorized_dirs: e.target.value.split('\n').filter(Boolean) })}
                      style={{ marginTop: 6 }}
                    />
                  </div>
                ),
              },
              {
                key: 'files',
                label: '配置文件',
                children: (
                  <div>
                    {([
                      ['agent_md', 'AGENT.md · 系统提示词'],
                      ['soul_md', 'SOUL.md · lead 画像'],
                      ['profile_md', 'PROFILE.md · 用户画像'],
                      ['memory_md', 'MEMORY.md · 长期记忆'],
                    ] as const).map(([key, label]) => (
                      <div key={key} style={{ marginBottom: 12 }}>
                        <label>{label}</label>
                        <Input.TextArea
                          rows={5}
                          value={current[key]}
                          onChange={(e) => setCurrent({ ...current, [key]: e.target.value })}
                          style={{ marginTop: 6, fontFamily: 'monospace', fontSize: 13 }}
                        />
                      </div>
                    ))}
                  </div>
                ),
              },
              {
                key: 'skills',
                label: '关联技能',
                children: (
                  <Select
                    mode="multiple"
                    style={{ width: '100%' }}
                    placeholder="选择可使用的 skill"
                    value={current.enabled_skill_ids}
                    onChange={(v) => setCurrent({ ...current, enabled_skill_ids: v })}
                    options={skills.map((s) => ({ value: s.id, label: s.name }))}
                  />
                ),
              },
              {
                key: 'tools',
                label: '关联工具',
                children: (
                  <div>
                    <div style={{ marginBottom: 8, fontSize: 12, opacity: 0.6 }}>
                      配置的 MCP server：{mcpServers.map((s) => s.name).join('、') || '无'}
                    </div>
                    <Select
                      mode="tags"
                      style={{ width: '100%' }}
                      placeholder="输入授权的 MCP 工具名"
                      value={current.authorized_mcp_tools}
                      onChange={(v) => setCurrent({ ...current, authorized_mcp_tools: v })}
                    />
                  </div>
                ),
              },
            ]}
          />
        )}
      </Drawer>
    </PageContainer>
  )
}
