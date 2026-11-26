import { useEffect, useState } from 'react'
import { Button, Input, Tree, message } from 'antd'
import { ArrowLeftOutlined, BugOutlined, SaveOutlined } from '@ant-design/icons'
import type { DataNode } from 'antd/es/tree'
import { api } from '../api'
import type { Skill } from '../api'

interface Props {
  skillId: string
  onBack: () => void
  onDebug: () => void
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

/** skill 详情页：顶部信息 / 左目录树 / 中间可编辑文件内容 */
export default function SkillDetail({ skillId, onBack, onDebug }: Props) {
  const [skill, setSkill] = useState<Skill | null>(null)
  const [files, setFiles] = useState<string[]>([])
  const [selectedFile, setSelectedFile] = useState('SKILL.md')
  const [fileContent, setFileContent] = useState('')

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

  const saveFile = async () => {
    if (!selectedFile) return
    await api.writeSkillFile(skillId, selectedFile, fileContent)
    message.success('已保存')
    loadFiles()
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

        {/* 中：可编辑文件内容 */}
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
      </div>
    </div>
  )
}
