import { Button, Drawer, Space } from 'antd'
import type { ReactNode } from 'react'

interface Props {
  open: boolean
  title: string
  loading?: boolean
  width?: number
  onClose: () => void
  onSubmit: () => void
  children: ReactNode
}

/** 可复用表单抽屉：用于新建/编辑（非弹框，符合 UI 规范） */
export default function FormDrawer({ open, title, loading, width = 560, onClose, onSubmit, children }: Props) {
  return (
    <Drawer
      open={open}
      title={title}
      width={width}
      onClose={onClose}
      destroyOnClose
      footer={
        <Space style={{ float: 'right' }}>
          <Button onClick={onClose}>取消</Button>
          <Button type="primary" loading={loading} onClick={onSubmit}>
            保存
          </Button>
        </Space>
      }
    >
      {children}
    </Drawer>
  )
}
