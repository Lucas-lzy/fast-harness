import type { ReactNode } from 'react'

interface Props {
  extra?: ReactNode
  children: ReactNode
}

/** 可复用页面容器：内容随窗口自适应；标题由顶部栏展示，页内不再重复 */
export default function PageContainer({ extra, children }: Props) {
  return (
    <div style={{ padding: 24 }}>
      {extra && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 16, flexWrap: 'wrap', gap: 8 }}>
          {extra}
        </div>
      )}
      {children}
    </div>
  )
}
