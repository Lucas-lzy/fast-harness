import { List, Empty, Button } from 'antd'
import { DeleteOutlined } from '@ant-design/icons'
import type { Session } from '../api'

interface Props {
  agentId: string
  sessions: Session[]
  onResume: (id: string) => void
  onDelete: (id: string) => void
}

/** 历史会话：列表浏览，恢复或删除 */
export default function HistoryPage({ agentId, sessions, onResume, onDelete }: Props) {
  if (!agentId) {
    return <Empty style={{ marginTop: 80 }} description="请先在当前对话页选择一个智能体" />
  }
  return (
    <div style={{ padding: 20, maxWidth: 720, margin: '0 auto' }}>
      <h3 style={{ marginTop: 0 }}>历史会话</h3>
      <List
        dataSource={sessions}
        locale={{ emptyText: '暂无历史会话' }}
        renderItem={(s) => (
          <List.Item
            style={{ cursor: 'pointer' }}
            onClick={() => onResume(s.id)}
            actions={[
              <Button
                key="d"
                size="small"
                type="text"
                danger
                icon={<DeleteOutlined />}
                onClick={(e) => {
                  e.stopPropagation()
                  onDelete(s.id)
                }}
              />,
            ]}
          >
            <List.Item.Meta title={s.title} description={`${s.messages.length} 条消息`} />
          </List.Item>
        )}
      />
    </div>
  )
}
