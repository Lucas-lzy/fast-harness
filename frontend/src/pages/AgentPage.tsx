import { useEffect, useState } from 'react'
import { Button, Card, Empty, Modal, Tag, Tooltip, message } from 'antd'
import { DeleteOutlined, EditOutlined, PlusOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { LeadAgent } from '../api'
import PageContainer from '../components/PageContainer'
import TableActions from '../components/TableActions'
import AgentEdit from './AgentEdit'

/** ISO 时间字符串转本地 `YYYY-MM-DD HH:mm` */
function formatDateTime(iso: string): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

/** 智能体管理：卡片列表页 -> 编辑页（四块配置区域） */
export default function AgentPage() {
  const [view, setView] = useState<'list' | 'edit'>('list')
  const [agentId, setAgentId] = useState('')
  const [agents, setAgents] = useState<LeadAgent[]>([])

  const load = () => {
    api.listLeadAgents().then(setAgents).catch((e) => message.error(String(e)))
  }
  useEffect(() => {
    load()
  }, [])

  const del = (a: LeadAgent) => {
    Modal.confirm({
      title: `删除智能体「${a.name}」？`,
      content: '将同时删除其工作空间与配置文件，不可恢复。',
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: () => api.deleteLeadAgent(a.id).then(load),
    })
  }

  if (view === 'edit') {
    return (
      <AgentEdit
        agentId={agentId}
        onBack={() => {
          setView('list')
          load()
        }}
      />
    )
  }

  return (
    <PageContainer
      extra={
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setAgentId('')
            setView('edit')
          }}
        >
          新建智能体
        </Button>
      }
    >
      {agents.length === 0 ? (
        <Empty description="还没有智能体，先创建一个吧" style={{ padding: '80px 0', border: '1px dashed rgba(128,128,128,0.2)', borderRadius: 12 }}>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              setAgentId('')
              setView('edit')
            }}
          >
            新建智能体
          </Button>
        </Empty>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 16 }}>
          {agents.map((a) => (
            <Card key={a.id} size="small" style={{ borderRadius: 12 }}>
              {/* 名称 */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <Tag color="green" style={{ margin: 0 }}>
                  智能体
                </Tag>
                <b style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.name}</b>
                {a.is_builtin && (
                  <Tag color="gold" style={{ margin: 0, flexShrink: 0 }}>
                    内置
                  </Tag>
                )}
              </div>
              {/* 描述 */}
              <Tooltip title={a.description}>
                <div
                  style={{
                    fontSize: 12,
                    opacity: 0.65,
                    marginTop: 6,
                    minHeight: 34,
                    display: '-webkit-box',
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical',
                    overflow: 'hidden',
                  }}
                >
                  {a.description || '（无描述）'}
                </div>
              </Tooltip>
              {/* 分隔线 */}
              <div style={{ borderTop: '1px solid rgba(128,128,128,0.12)', margin: '10px 0' }} />
              {/* 工作空间目录 */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12 }}>
                <span style={{ opacity: 0.5, flexShrink: 0 }}>工作空间</span>
                <Tooltip title={a.workspace || '保存后生成'}>
                  <span style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.workspace || '（保存后生成）'}</span>
                </Tooltip>
              </div>
              {/* 授权目录 */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, marginTop: 6 }}>
                <span style={{ opacity: 0.5, flexShrink: 0 }}>授权目录</span>
                <Tooltip title={a.authorized_dirs.length ? a.authorized_dirs.join('\n') : '无'}>
                  <span style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {a.authorized_dirs.length ? a.authorized_dirs.join('、') : '（无）'}
                  </span>
                </Tooltip>
              </div>
              {/* 统计 + 更新时间 */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 10, fontSize: 11, opacity: 0.6 }}>
                <span>技能 {a.enabled_skill_ids.length}</span>
                <span>工具 {a.authorized_mcp_tools.length}</span>
                <span style={{ marginLeft: 'auto' }}>更新 {formatDateTime(a.updated_at)}</span>
              </div>
              {/* 操作 */}
              <div style={{ marginTop: 10, display: 'flex', justifyContent: 'flex-end', borderTop: '1px solid rgba(128,128,128,0.12)', paddingTop: 8 }}>
                <TableActions
                  actions={[
                    {
                      key: 'edit',
                      icon: <EditOutlined />,
                      label: '编辑',
                      onClick: () => {
                        setAgentId(a.id)
                        setView('edit')
                      },
                    },
                    ...(a.is_builtin ? [] : [{ key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true, onClick: () => del(a) }]),
                  ]}
                />
              </div>
            </Card>
          ))}
        </div>
      )}
    </PageContainer>
  )
}
