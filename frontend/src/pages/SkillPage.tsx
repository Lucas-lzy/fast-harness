import { useEffect, useState } from 'react'
import { Button, Card, Drawer, Empty, Input, Select, Space, Tag, message } from 'antd'
import { DeleteOutlined, ImportOutlined, PlusOutlined, SendOutlined, ThunderboltOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { LeadAgent, Skill } from '../api'
import PageContainer from '../components/PageContainer'
import TableActions from '../components/TableActions'
import SkillCreate from './SkillCreate'
import SkillDebug from './SkillDebug'
import SkillDetail from './SkillDetail'

/** 技能管理：卡片列表 + 新建/导入/发布，可进入创建页/详情页/调试页 */
export default function SkillPage() {
  const [view, setView] = useState<'list' | 'create' | 'detail' | 'debug'>('list')
  const [skillId, setSkillId] = useState('')
  const [skills, setSkills] = useState<Skill[]>([])
  const [agents, setAgents] = useState<LeadAgent[]>([])
  const [importOpen, setImportOpen] = useState(false)
  const [importDir, setImportDir] = useState('')
  const [publishSkill, setPublishSkill] = useState<Skill | null>(null)
  const [selectedAgentIds, setSelectedAgentIds] = useState<string[]>([])

  const load = () => {
    api.listSkills().then(setSkills).catch((e) => message.error(String(e)))
  }
  useEffect(() => {
    load()
    api.listLeadAgents().then(setAgents).catch(() => setAgents([]))
  }, [])

  const importSkill = async () => {
    if (!importDir.trim()) return message.error('请输入 skill 包目录路径')
    try {
      await api.importSkill(importDir)
      message.success('已导入')
      setImportOpen(false)
      setImportDir('')
      load()
    } catch (e) {
      message.error(String(e))
    }
  }

  const del = async (id: string) => {
    await api.deleteSkill(id)
    load()
  }

  const openPublish = (s: Skill) => {
    setPublishSkill(s)
    setSelectedAgentIds(s.authorized_lead_agent_ids)
  }

  const doPublish = async () => {
    if (!publishSkill) return
    await api.publishSkill(publishSkill.id, selectedAgentIds)
    message.success('已发布')
    setPublishSkill(null)
    load()
  }

  if (view === 'create') {
    return <SkillCreate onBack={() => setView('list')} onSaved={() => { setView('list'); load() }} />
  }
  if (view === 'detail') {
    return <SkillDetail skillId={skillId} onBack={() => { setView('list'); load() }} onDebug={() => setView('debug')} />
  }
  if (view === 'debug') {
    return <SkillDebug skillId={skillId} onBack={() => setView('detail')} />
  }

  return (
    <PageContainer
      extra={
        <Space>
          <Button icon={<ImportOutlined />} onClick={() => setImportOpen(true)}>
            导入 skill
          </Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setView('create')}>
            新建 skill
          </Button>
        </Space>
      }
    >
      {skills.length === 0 ? (
        <Empty description="还没有 skill，可以自然语言创建或外部导入" style={{ padding: '80px 0', border: '1px dashed rgba(128,128,128,0.2)', borderRadius: 12 }}>
          <Space>
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setView('create')}>
              新建 skill
            </Button>
            <Button icon={<ImportOutlined />} onClick={() => setImportOpen(true)}>
              导入 skill
            </Button>
          </Space>
        </Empty>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 16 }}>
          {skills.map((s) => (
            <Card key={s.id} size="small" style={{ borderRadius: 12, cursor: 'pointer' }} onClick={() => { setSkillId(s.id); setView('detail') }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <ThunderboltOutlined style={{ color: '#a78bfa', fontSize: 18 }} />
                <Tag color="purple" style={{ margin: 0 }}>Skill</Tag>
                <b>{s.name}</b>
              </div>
              <div style={{ fontSize: 13, opacity: 0.65, marginTop: 8, minHeight: 40 }}>{s.description || '（无描述）'}</div>
              <div style={{ marginTop: 12, display: 'flex', justifyContent: 'flex-end' }} onClick={(e) => e.stopPropagation()}>
                <TableActions
                  actions={[
                    { key: 'publish', icon: <SendOutlined />, label: '发布', onClick: () => openPublish(s) },
                    { key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true, onClick: () => del(s.id) },
                  ]}
                />
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* 导入 */}
      <Drawer open={importOpen} title="导入 skill" width={480} onClose={() => setImportOpen(false)} footer={<Button type="primary" onClick={importSkill}>导入</Button>}>
        <label>skill 包目录路径</label>
        <Input value={importDir} onChange={(e) => setImportDir(e.target.value)} placeholder="含 skill.json + instructions.md + scripts/ 的目录" style={{ marginTop: 6 }} />
        <div style={{ marginTop: 10, fontSize: 12, opacity: 0.6 }}>skill 包需包含 skill.json（名称/描述/作者/版本）和 instructions.md（指令）</div>
      </Drawer>

      {/* 发布 */}
      <Drawer open={!!publishSkill} title={`发布 skill「${publishSkill?.name ?? ''}」`} width={480} onClose={() => setPublishSkill(null)} footer={<Button type="primary" onClick={doPublish}>发布</Button>}>
        <label>授权给哪些 lead agent（留空 = 默认授权全部）</label>
        <Select
          mode="multiple"
          style={{ width: '100%', marginTop: 8 }}
          placeholder="选择 agent"
          value={selectedAgentIds}
          onChange={setSelectedAgentIds}
          options={agents.map((a) => ({ value: a.id, label: a.name }))}
        />
        <div style={{ marginTop: 10, fontSize: 12, opacity: 0.6 }}>不选择时发布后默认所有 agent 可用</div>
      </Drawer>
    </PageContainer>
  )
}
