import { useState } from 'react'
import { Button, Input, Space, message } from 'antd'
import { api } from '../api'

interface Props {
  onBack: () => void
  onSaved: () => void
}

/** 新建 skill 页面：填写名称 + 作用，保存后回列表 */
export default function SkillCreate({ onBack, onSaved }: Props) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')

  const save = async () => {
    if (!name.trim()) return message.error('请填写技能名称')
    if (!description.trim()) return message.error('请填写技能作用')
    await api.createSkill({
      id: '', name, description, instructions: '', params: {}, author: '', version: '',
      scripts_dir: '', authorized_lead_agent_ids: [], enabled: true,
    })
    message.success('已创建，可在详情页生成指令')
    onSaved()
  }

  return (
    <div style={{ padding: 24, maxWidth: 560 }}>
      <h3 style={{ marginTop: 0 }}>新建 skill</h3>
      <label>技能名称</label>
      <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="如：英文翻译" style={{ marginTop: 6, marginBottom: 14 }} />
      <label>技能作用</label>
      <Input.TextArea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="描述这个技能做什么" style={{ marginTop: 6, marginBottom: 16 }} />
      <Space>
        <Button onClick={onBack}>取消</Button>
        <Button type="primary" onClick={save}>
          保存
        </Button>
      </Space>
    </div>
  )
}
