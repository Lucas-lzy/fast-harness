import { useEffect, useState } from 'react'
import { Button, Card, Drawer, Empty, Input, message } from 'antd'
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { Skill } from '../api'
import PageContainer from '../components/PageContainer'
import TableActions from '../components/TableActions'

/** 技能管理：skill 卡片展示 + 自然语言构建 */
export default function SkillPage() {
  const [skills, setSkills] = useState<Skill[]>([])
  const [buildOpen, setBuildOpen] = useState(false)
  const [desc, setDesc] = useState('')
  const [draft, setDraft] = useState<Skill | null>(null)
  const [generating, setGenerating] = useState(false)

  const load = () => {
    api.listSkills().then(setSkills).catch((e) => message.error(String(e)))
  }
  useEffect(() => load(), [])

  const generate = async () => {
    if (!desc.trim()) return message.error('请描述想要的 skill')
    setGenerating(true)
    try {
      setDraft(await api.generateSkill(desc))
    } catch (e) {
      message.error(String(e))
    } finally {
      setGenerating(false)
    }
  }

  const create = async () => {
    if (!draft) return message.error('请先生成 skill')
    await api.createSkill(draft)
    message.success('已创建')
    setBuildOpen(false)
    setDesc('')
    setDraft(null)
    load()
  }

  const del = async (id: string) => {
    await api.deleteSkill(id)
    load()
  }

  return (
    <PageContainer
      extra={
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setBuildOpen(true)}>
          自然语言构建 skill
        </Button>
      }
    >
      {skills.length === 0 ? (
        <Empty description="还没有 skill，可以用自然语言快速构建一个" style={{ padding: '80px 0', border: '1px dashed rgba(128,128,128,0.2)', borderRadius: 12 }}>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setBuildOpen(true)}>
            自然语言构建 skill
          </Button>
        </Empty>
      ) : (
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 16 }}>
        {skills.map((s) => (
          <Card key={s.id} size="small" style={{ borderRadius: 12 }}>
            <div style={{ fontWeight: 600 }}>{s.name}</div>
            <div style={{ fontSize: 13, opacity: 0.65, marginTop: 6, minHeight: 40 }}>{s.description || '（无描述）'}</div>
            <div style={{ marginTop: 12, display: 'flex', justifyContent: 'flex-end' }}>
              <TableActions actions={[{ key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true, onClick: () => del(s.id) }]} />
            </div>
          </Card>
        ))}
      </div>
      )}

      <Drawer
        open={buildOpen}
        title="自然语言构建 skill"
        width={560}
        onClose={() => setBuildOpen(false)}
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
            <Button onClick={() => setBuildOpen(false)}>取消</Button>
            <Button type="primary" onClick={create} disabled={!draft}>
              创建 skill
            </Button>
          </div>
        }
      >
        <Input.TextArea rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="描述你想要的能力，如：把英文翻译成中文" />
        <Button type="primary" loading={generating} onClick={generate} style={{ marginTop: 10 }}>
          生成
        </Button>
        {draft && (
          <div style={{ marginTop: 16 }}>
            <label>名称</label>
            <Input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} style={{ marginTop: 6, marginBottom: 10 }} />
            <label>描述</label>
            <Input value={draft.description} onChange={(e) => setDraft({ ...draft, description: e.target.value })} style={{ marginTop: 6, marginBottom: 10 }} />
            <label>指令</label>
            <Input.TextArea rows={5} value={draft.instructions} onChange={(e) => setDraft({ ...draft, instructions: e.target.value })} style={{ marginTop: 6 }} />
          </div>
        )}
      </Drawer>
    </PageContainer>
  )
}
