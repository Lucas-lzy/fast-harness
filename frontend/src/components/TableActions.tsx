import { Button, Dropdown, Space, Tooltip } from 'antd'
import { MoreOutlined } from '@ant-design/icons'
import type { ReactNode } from 'react'

export interface TableAction {
  key: string
  icon: ReactNode
  label: string
  danger?: boolean
  onClick: () => void
}

interface Props {
  actions: TableAction[]
  maxVisible?: number
}

/** 可复用表格操作列：图标按钮 + tooltip，单行；溢出收进「更多」下拉 */
export default function TableActions({ actions, maxVisible = 3 }: Props) {
  const visible = actions.slice(0, maxVisible)
  const overflow = actions.slice(maxVisible)
  return (
    <Space size={2} style={{ whiteSpace: 'nowrap' }}>
      {visible.map((a) => (
        <Tooltip key={a.key} title={a.label}>
          <Button size="small" type="text" danger={a.danger} icon={a.icon} onClick={a.onClick} />
        </Tooltip>
      ))}
      {overflow.length > 0 && (
        <Dropdown
          trigger={['click']}
          menu={{
            items: overflow.map((a) => ({ key: a.key, label: a.label, danger: a.danger, onClick: a.onClick })),
          }}
        >
          <Button size="small" type="text" icon={<MoreOutlined />} />
        </Dropdown>
      )}
    </Space>
  )
}
