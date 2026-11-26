import { useEffect, useState } from 'react'
import { Button, Card, Drawer, Empty, Input, Modal, Select, Spin, Switch, Tag, message } from 'antd'
import { DeleteOutlined, EditOutlined, PlayCircleOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { MCPServer } from '../api'
import FormDrawer from '../components/FormDrawer'
import PageContainer from '../components/PageContainer'
import TableActions from '../components/TableActions'

interface McpTool {
  name: string
  description: string
  parameters: unknown
}

/** 工具管理：MCP server 卡片 + 测试抽屉 + 增删改查 */
export default function ToolPage() {
  const [servers, setServers] = useState<MCPServer[]>([])
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<MCPServer | null>(null)
  const [name, setName] = useState('')
  const [transport, setTransport] = useState('stdio')
  const [command, setCommand] = useState('')
  const [args, setArgs] = useState('')
  const [url, setUrl] = useState('')
  const [apiKey, setApiKey] = useState('')

  // 测试抽屉状态
  const [testServer, setTestServer] = useState<MCPServer | null>(null)
  const [tools, setTools] = useState<McpTool[]>([])
  const [loading, setLoading] = useState(false)
  const [testingTool, setTestingTool] = useState<string | null>(null)
  const [testArgs, setTestArgs] = useState('{}')
  const [testResult, setTestResult] = useState('')
  const [calling, setCalling] = useState(false)

  const load = () => {
    api.listMcpServers().then(setServers).catch((e) => message.error(String(e)))
  }
  useEffect(() => load(), [])

  const openNew = () => {
    setEditing(null)
    setName('')
    setTransport('stdio')
    setCommand('')
    setArgs('')
    setUrl('')
    setApiKey('')
    setOpen(true)
  }

  const openEdit = (s: MCPServer) => {
    setEditing(s)
    setName(s.name)
    setTransport(s.transport)
    setCommand((s.config.command as string) ?? '')
    setArgs(((s.config.args as string[]) ?? []).join(' '))
    setUrl((s.config.url as string) ?? '')
    setApiKey('')
    setOpen(true)
  }

  const submit = async () => {
    if (!name.trim()) return message.error('请填写名称')
    const config = transport === 'stdio' ? { command, args: args.split(/\s+/).filter(Boolean) } : { url, api_key: apiKey }
    if (transport === 'stdio' && !command) return message.error('stdio 方式的命令必填')
    if (transport !== 'stdio' && !url) return message.error('远程方式的 URL 必填')
    const s: MCPServer = { id: editing?.id ?? '', name, transport, config, enabled: editing?.enabled ?? true }
    if (editing) {
      await api.updateMcpServer(s)
    } else {
      await api.createMcpServer(s)
    }
    message.success('已保存')
    setOpen(false)
    load()
  }

  const toggle = async (s: MCPServer) => {
    await api.updateMcpServer({ ...s, enabled: !s.enabled })
    load()
  }

  const del = (s: MCPServer) => {
    Modal.confirm({
      title: `删除 MCP server「${s.name}」？`,
      okText: '删除',
      okButtonProps: { danger: true },
      onOk: () => api.deleteMcpServer(s.id).then(load),
    })
  }

  const loadTools = async (s: MCPServer) => {
    setTestServer(s)
    setTools([])
    setTestingTool(null)
    setTestResult('')
    setLoading(true)
    try {
      setTools(await api.listMcpTools(s.id))
    } catch (e) {
      message.error(String(e))
    } finally {
      setLoading(false)
    }
  }

  const callTool = async (toolName: string) => {
    if (!testServer) return
    let parsed: Record<string, unknown>
    try {
      parsed = JSON.parse(testArgs || '{}')
    } catch {
      return message.error('参数不是合法 JSON')
    }
    setCalling(true)
    setTestResult('')
    try {
      const r = await api.callMcpTool(testServer.id, toolName, parsed)
      setTestResult(r.result)
    } catch (e) {
      setTestResult('调用失败：' + String(e))
    } finally {
      setCalling(false)
    }
  }

  const configText = (s: MCPServer) =>
    s.transport === 'stdio' ? `${s.config.command ?? ''} ${((s.config.args as string[]) ?? []).join(' ')}` : ((s.config.url as string) ?? '')

  return (
    <PageContainer
      extra={
        <Button type="primary" icon={<PlusOutlined />} onClick={openNew}>
          新增 MCP server
        </Button>
      }
    >
      {servers.length === 0 ? (
        <Empty description="还没有 MCP server" style={{ padding: '80px 0', border: '1px dashed rgba(128,128,128,0.2)', borderRadius: 12 }}>
          <Button type="primary" icon={<PlusOutlined />} onClick={openNew}>
            新增 MCP server
          </Button>
        </Empty>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 16 }}>
          {servers.map((s) => (
            <Card key={s.id} size="small" style={{ borderRadius: 12, cursor: 'pointer' }} onClick={() => loadTools(s)}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <Tag color="blue" style={{ marginBottom: 4 }}>MCP</Tag>
                  <div style={{ fontWeight: 600 }}>{s.name}</div>
                  <div style={{ fontSize: 12, opacity: 0.55, marginTop: 2 }}>{s.transport}</div>
                </div>
                <div onClick={(e) => e.stopPropagation()}>
                  <Switch checked={s.enabled} onChange={() => toggle(s)} />
                </div>
              </div>
              <div style={{ fontSize: 13, marginTop: 10, opacity: 0.75, wordBreak: 'break-all', minHeight: 20 }}>{configText(s)}</div>
              <div style={{ marginTop: 12, display: 'flex', justifyContent: 'flex-end' }} onClick={(e) => e.stopPropagation()}>
                <TableActions
                  actions={[
                    { key: 'test', icon: <PlayCircleOutlined />, label: '测试', onClick: () => loadTools(s) },
                    { key: 'edit', icon: <EditOutlined />, label: '编辑', onClick: () => openEdit(s) },
                    { key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true, onClick: () => del(s) },
                  ]}
                />
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* 表单抽屉 */}
      <FormDrawer open={open} title={editing ? '编辑 MCP server' : '新增 MCP server'} onClose={() => setOpen(false)} onSubmit={submit} width={480}>
        <div style={{ marginBottom: 12 }}>
          <label>名称</label>
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="如：文件系统服务" style={{ marginTop: 6 }} />
        </div>
        <div style={{ marginBottom: 12 }}>
          <label>传输方式</label>
          <Select
            value={transport}
            onChange={setTransport}
            style={{ width: '100%', marginTop: 6 }}
            options={[
              { value: 'stdio', label: 'stdio（本地进程）' },
              { value: 'sse', label: 'SSE（远程）' },
              { value: 'streamable_http', label: 'Streamable HTTP（远程）' },
            ]}
          />
        </div>
        {transport === 'stdio' ? (
          <>
            <div style={{ marginBottom: 12 }}>
              <label>命令（必填）</label>
              <Input value={command} onChange={(e) => setCommand(e.target.value)} placeholder="如 .venv/Scripts/python.exe" style={{ marginTop: 6 }} />
            </div>
            <div style={{ marginBottom: 12 }}>
              <label>参数（空格分隔）</label>
              <Input value={args} onChange={(e) => setArgs(e.target.value)} placeholder="如 server.py" style={{ marginTop: 6 }} />
            </div>
          </>
        ) : (
          <>
            <div style={{ marginBottom: 12 }}>
              <label>URL（必填）</label>
              <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://localhost:8000/sse" style={{ marginTop: 6 }} />
            </div>
            <div style={{ marginBottom: 12 }}>
              <label>API Key（可选）</label>
              <Input.Password value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder={editing ? '留空则不修改' : 'API Key'} style={{ marginTop: 6 }} />
            </div>
          </>
        )}
      </FormDrawer>

      {/* 测试抽屉 */}
      <Drawer
        open={!!testServer}
        title={testServer ? `测试 ${testServer.name}` : ''}
        width={640}
        onClose={() => setTestServer(null)}
        extra={
          testServer && (
            <Button icon={<ReloadOutlined />} size="small" onClick={() => loadTools(testServer)}>
              刷新
            </Button>
          )
        }
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: 60 }}>
            <Spin />
          </div>
        ) : (
          <div>
            {tools.length === 0 ? (
              <Empty description="未发现工具" />
            ) : (
              tools.map((t) => (
                <div key={t.name} style={{ border: '1px solid rgba(128,128,128,0.15)', borderRadius: 12, padding: 14, marginBottom: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <b>{t.name}</b>
                      {t.description && <div style={{ fontSize: 12, opacity: 0.6, marginTop: 4 }}>{t.description}</div>}
                    </div>
                    <Button size="small" icon={<PlayCircleOutlined />} onClick={() => { setTestingTool(testingTool === t.name ? null : t.name); setTestArgs('{}'); setTestResult('') }}>
                      {testingTool === t.name ? '收起' : '测试'}
                    </Button>
                  </div>
                  {testingTool === t.name && (
                    <div style={{ marginTop: 12 }}>
                      <Input.TextArea rows={3} value={testArgs} onChange={(e) => setTestArgs(e.target.value)} style={{ fontFamily: 'monospace', fontSize: 13 }} placeholder='{"参数名": "值"}' />
                      <div style={{ marginTop: 8, display: 'flex', gap: 8, alignItems: 'center' }}>
                        <Button type="primary" size="small" loading={calling} onClick={() => callTool(t.name)}>
                          调用
                        </Button>
                        {testResult && <Tag color={testResult.startsWith('调用失败') ? 'red' : 'green'} style={{ whiteSpace: 'pre-wrap' }}>{testResult}</Tag>}
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </Drawer>
    </PageContainer>
  )
}
