import { useEffect, useState } from 'react'
import { Button, Empty, Input, Modal, Select, Table, Tag, message } from 'antd'
import { DeleteOutlined, EditOutlined, PlayCircleOutlined, PlusOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { ModelGroup } from '../api'
import FormDrawer from '../components/FormDrawer'
import PageContainer from '../components/PageContainer'
import TableActions from '../components/TableActions'

type ThemeMode = 'dark' | 'light' | 'system'

interface Props {
  themeMode: ThemeMode
  onThemeChange: (mode: ThemeMode) => void
}

/** 单个模型配置表单字段 */
const emptyModel = { base_url: '', api_key: '', model: '' }

/** 系统设置：模型组 + UI 主题 */
export default function SettingsPage({ themeMode, onThemeChange }: Props) {
  const [groups, setGroups] = useState<ModelGroup[]>([])
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<ModelGroup | null>(null)
  const [name, setName] = useState('')
  const [pro, setPro] = useState(emptyModel)
  const [fast, setFast] = useState(emptyModel)
  const [vlm, setVlm] = useState(emptyModel)

  const load = () => {
    api.listModelGroups().then(setGroups).catch((e) => message.error(String(e)))
  }
  useEffect(() => load(), [])

  const openNew = () => {
    setEditing(null)
    setName('')
    setPro({ ...emptyModel })
    setFast({ ...emptyModel })
    setVlm({ ...emptyModel })
    setOpen(true)
  }

  const openEdit = (g: ModelGroup) => {
    setEditing(g)
    setName(g.name)
    setPro(g.pro)
    setFast(g.fast)
    setVlm(g.vlm)
    setOpen(true)
  }

  const submit = async () => {
    if (!name.trim()) return message.error('请填写名称')
    if (!pro.base_url || !pro.model) return message.error('pro 模型的 Base URL 和模型名必填')
    if (!editing && !pro.api_key) return message.error('新建时 pro 模型的 API Key 必填')
    const g: ModelGroup = { id: editing?.id ?? '', name, enabled: editing?.enabled ?? false, pro, fast, vlm }
    if (editing) {
      await api.updateModelGroup(g)
    } else {
      await api.createModelGroup(g)
    }
    message.success('已保存')
    setOpen(false)
    load()
  }

  const enable = async (id: string) => {
    await api.enableModelGroup(id)
    load()
  }

  const del = (g: ModelGroup) => {
    if (g.enabled) {
      Modal.confirm({
        title: '删除启用中的模型组？',
        content: '该模型组正在使用，删除后需重新配置并启用新的模型组。',
        okText: '删除',
        okButtonProps: { danger: true },
        onOk: () => api.deleteModelGroup(g.id).then(load),
      })
    } else {
      api.deleteModelGroup(g.id).then(load)
    }
  }

  const modelInputs = (label: string, value: typeof emptyModel, setter: (v: typeof emptyModel) => void, required: boolean) => (
    <div style={{ border: '1px solid rgba(128,128,128,0.18)', borderRadius: 12, padding: 14, marginBottom: 14 }}>
      <b>{label}</b>
      <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <Input placeholder={`Base URL${required ? '（必填）' : ''}`} value={value.base_url} onChange={(e) => setter({ ...value, base_url: e.target.value })} />
        <Input.Password placeholder={editing ? 'API Key（留空则不修改）' : 'API Key'} value={value.api_key} onChange={(e) => setter({ ...value, api_key: e.target.value })} />
        <Input placeholder={`模型名${required ? '（必填）' : ''}`} value={value.model} onChange={(e) => setter({ ...value, model: e.target.value })} />
      </div>
    </div>
  )

  const columns = [
    { title: '模型组', dataIndex: 'name' },
    { title: 'pro', render: (_: unknown, g: ModelGroup) => g.pro.model || '-' },
    { title: '快速', render: (_: unknown, g: ModelGroup) => g.fast.model || '-' },
    { title: '多模态', render: (_: unknown, g: ModelGroup) => g.vlm.model || '-' },
    {
      title: '状态',
      render: (_: unknown, g: ModelGroup) => (g.enabled ? <Tag color="green">启用中</Tag> : <Tag>未启用</Tag>),
    },
    {
      title: '操作',
      render: (_: unknown, g: ModelGroup) => (
        <TableActions
          actions={[
            ...(!g.enabled ? [{ key: 'enable', icon: <PlayCircleOutlined />, label: '启用', onClick: () => enable(g.id) }] : []),
            { key: 'edit', icon: <EditOutlined />, label: '编辑', onClick: () => openEdit(g) },
            { key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true, onClick: () => del(g) },
          ]}
        />
      ),
    },
  ]

  return (
    <PageContainer>
      <h4 style={{ marginTop: 0 }}>模型组</h4>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12, alignItems: 'center' }}>
        <span style={{ fontSize: 13, opacity: 0.6 }}>一个模型组包含 vlm / 快速 / pro 三个模型，同时只启用一个</span>
        <Button type="primary" icon={<PlusOutlined />} onClick={openNew}>
          新建模型组
        </Button>
      </div>
      {groups.length === 0 ? (
        <Empty description="还没有模型组，先配置一个吧" style={{ padding: '80px 0', border: '1px dashed rgba(128,128,128,0.2)', borderRadius: 12 }}>
          <Button type="primary" icon={<PlusOutlined />} onClick={openNew}>
            新建模型组
          </Button>
        </Empty>
      ) : (
        <div style={{ borderRadius: 12, overflow: 'hidden', border: '1px solid rgba(128,128,128,0.15)' }}>
          <Table rowKey="id" dataSource={groups} columns={columns} pagination={false} scroll={{ y: 420, x: 720 }} />
        </div>
      )}

      <h4 style={{ marginTop: 32 }}>UI 主题</h4>
      <Select
        style={{ width: 200 }}
        value={themeMode}
        onChange={onThemeChange}
        options={[
          { value: 'dark', label: '深色' },
          { value: 'light', label: '浅色' },
          { value: 'system', label: '跟随系统' },
        ]}
      />

      <FormDrawer open={open} title={editing ? '编辑模型组' : '新建模型组'} onClose={() => setOpen(false)} onSubmit={submit} width={520}>
        <div style={{ marginBottom: 12 }}>
          <label>名称</label>
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="如：默认组" style={{ marginTop: 6 }} />
        </div>
        {modelInputs('pro 模型', pro, setPro, true)}
        {modelInputs('快速模型', fast, setFast, false)}
        {modelInputs('vlm 模型', vlm, setVlm, false)}
      </FormDrawer>
    </PageContainer>
  )
}
