import { useState } from 'react'
import { Button, Checkbox, Empty, Input, Pagination, theme } from 'antd'
import { DeleteOutlined, MessageOutlined, SearchOutlined, SelectOutlined } from '@ant-design/icons'
import type { Session } from '../api'

const PAGE_SIZE = 10

interface Props {
  agentId: string
  sessions: Session[]
  onResume: (id: string) => void
  onDelete: (id: string) => void
}

/** ISO 时间字符串转本地 `YYYY-MM-DD HH:mm` */
function formatDateTime(iso: string): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

/** 相对时间：刚刚 / n 分钟前 / n 小时前 / n 天前 / 绝对时间 */
function relativeTime(iso: string): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const diff = Date.now() - d.getTime()
  const minutes = Math.floor(diff / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} 天前`
  return formatDateTime(iso)
}

/** 历史会话：搜索 + 分页 + 多选删除 */
export default function HistoryPage({ agentId, sessions, onResume, onDelete }: Props) {
  const { token } = theme.useToken()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [selectMode, setSelectMode] = useState(false)
  const [selected, setSelected] = useState<string[]>([])

  if (!agentId) {
    return <Empty style={{ marginTop: 80 }} description="请先在当前对话页选择一个智能体" />
  }

  const keyword = search.trim().toLowerCase()
  const filtered = keyword ? sessions.filter((s) => s.title.toLowerCase().includes(keyword)) : sessions
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const paged = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

  const toggleSelect = (id: string) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  const batchDelete = async () => {
    for (const id of selected) {
      await onDelete(id)
    }
    setSelected([])
    setSelectMode(false)
  }

  return (
    <div style={{ padding: 20, maxWidth: 760, margin: '0 auto' }}>
      {/* 顶部：搜索 + 多选 */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center' }}>
        <Input
          prefix={<SearchOutlined style={{ color: token.colorTextTertiary }} />}
          placeholder="搜索会话标题"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
          allowClear
          style={{ flex: 1 }}
        />
        {selectMode ? (
          <Button danger onClick={batchDelete} disabled={selected.length === 0}>
            删除选中{selected.length > 0 ? `（${selected.length}）` : ''}
          </Button>
        ) : (
          <Button icon={<SelectOutlined />} onClick={() => setSelectMode(true)}>
            多选
          </Button>
        )}
      </div>

      {filtered.length === 0 ? (
        <Empty description="暂无匹配的会话" style={{ padding: '60px 0', border: `1px dashed ${token.colorBorderSecondary}`, borderRadius: 12 }} />
      ) : (
        <>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {paged.map((s) => {
              const msgCount = s.messages.filter((m) => m.role === 'user').length
              return (
                <div
                  key={s.id}
                  onClick={() => (selectMode ? toggleSelect(s.id) : onResume(s.id))}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 12,
                    padding: '12px 16px',
                    borderRadius: 12,
                    border: `1px solid ${selected.includes(s.id) ? token.colorPrimary : token.colorBorderSecondary}`,
                    background: selected.includes(s.id) ? token.colorPrimaryBg : 'transparent',
                    cursor: 'pointer',
                    transition: 'background 0.15s, border-color 0.15s',
                  }}
                  onMouseEnter={(e) => {
                    if (!selectMode) {
                      e.currentTarget.style.background = token.colorFillTertiary
                      e.currentTarget.style.borderColor = token.colorPrimary
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!selectMode) {
                      e.currentTarget.style.background = selected.includes(s.id) ? token.colorPrimaryBg : 'transparent'
                      e.currentTarget.style.borderColor = selected.includes(s.id) ? token.colorPrimary : token.colorBorderSecondary
                    }
                  }}
                >
                  {selectMode && <Checkbox checked={selected.includes(s.id)} />}
                  <MessageOutlined style={{ color: token.colorPrimary, fontSize: 18, flexShrink: 0 }} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: 14, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.title}</div>
                    <div style={{ fontSize: 12, color: token.colorTextTertiary, marginTop: 2 }}>
                      {msgCount} 条消息 · {relativeTime(s.updated_at)}
                    </div>
                  </div>
                  {!selectMode && (
                    <Button
                      size="small"
                      type="text"
                      danger
                      icon={<DeleteOutlined />}
                      onClick={(e) => {
                        e.stopPropagation()
                        onDelete(s.id)
                      }}
                    />
                  )}
                </div>
              )
            })}
          </div>
          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'center', marginTop: 16 }}>
              <Pagination current={safePage} pageSize={PAGE_SIZE} total={filtered.length} onChange={setPage} showSizeChanger={false} />
            </div>
          )}
        </>
      )}
    </div>
  )
}
