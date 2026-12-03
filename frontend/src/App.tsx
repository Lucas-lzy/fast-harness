import { useEffect, useState } from 'react'
import { Button, ConfigProvider, Menu, theme as antdTheme } from 'antd'
import {
  ApiOutlined,
  HistoryOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  MessageOutlined,
  SettingOutlined,
  ThunderboltOutlined,
  UserOutlined,
} from '@ant-design/icons'
import zhCN from 'antd/locale/zh_CN'
import { api } from './api'
import type { Session } from './api'
import AgentPage from './pages/AgentPage'
import ChatPage from './pages/ChatPage'
import HistoryPage from './pages/HistoryPage'
import SettingsPage from './pages/SettingsPage'
import SkillPage from './pages/SkillPage'
import ToolPage from './pages/ToolPage'
import { darkTheme, lightTheme } from './theme'

type ThemeMode = 'dark' | 'light' | 'system'

/** 应用根组件：主题三态（深色/浅色/跟随系统）+ 落库持久化 */
export default function App() {
  const [themeMode, setThemeMode] = useState<ThemeMode>('system')
  const [systemDark, setSystemDark] = useState(() => window.matchMedia('(prefers-color-scheme: dark)').matches)

  // 从后端加载主题配置
  useEffect(() => {
    api
      .getSettings()
      .then((s) => {
        const t = s['theme']
        if (t === 'dark' || t === 'light' || t === 'system') setThemeMode(t)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const handler = (e: MediaQueryListEvent) => setSystemDark(e.matches)
    mq.addEventListener('change', handler)
    return () => mq.removeEventListener('change', handler)
  }, [])

  const isDark = themeMode === 'dark' || (themeMode === 'system' && systemDark)

  const changeTheme = (mode: ThemeMode) => {
    setThemeMode(mode)
    api.setSetting('theme', mode).catch(() => {})
  }

  return (
    <ConfigProvider locale={zhCN} theme={isDark ? darkTheme : lightTheme}>
      <Shell themeMode={themeMode} onThemeChange={changeTheme} />
    </ConfigProvider>
  )
}

/** 布局组件：在 ConfigProvider 内部，useToken 拿到正确的主题 token */
function Shell({ themeMode, onThemeChange }: { themeMode: ThemeMode; onThemeChange: (m: ThemeMode) => void }) {
  const { token } = antdTheme.useToken()
  const [page, setPage] = useState('chat')
  const [collapsed, setCollapsed] = useState(false)
  const [agentId, setAgentId] = useState('')
  const [sessions, setSessions] = useState<Session[]>([])
  const [sessionId, setSessionId] = useState('')
  const [builtinAgentId, setBuiltinAgentId] = useState('')

  // 初始化：默认选中内置「默认助手」，有历史则打开最新会话，否则新会话
  useEffect(() => {
    api
      .listLeadAgents()
      .then((agents) => {
        const builtin = agents.find((a) => a.is_builtin) || agents[0]
        if (!builtin) return
        setBuiltinAgentId(builtin.id)
        setAgentId(builtin.id)
        api
          .listSessions(builtin.id)
          .then((sessions) => {
            setSessions(sessions)
            setSessionId(sessions.length > 0 ? sessions[0].id : '')
          })
          .catch(() => setSessions([]))
      })
      .catch(() => {})
  }, [])

  const leftWidth = collapsed ? 56 : 232

  const handleAgentChange = (id: string) => {
    setAgentId(id)
    setSessionId('')
    if (id) {
      api.listSessions(id).then(setSessions).catch(() => setSessions([]))
    } else {
      setSessions([])
    }
  }

  const newSession = () => {
    // 新会话：不立即创建记录，首次发送消息时才创建（避免空会话入库）
    setSessionId('')
  }

  const ensureSession = async (): Promise<string> => {
    if (sessionId) return sessionId
    const targetId = agentId || builtinAgentId
    if (!targetId) return ''
    const s = await api.createSession(targetId)
    setSessions((prev) => [s, ...prev])
    setSessionId(s.id)
    return s.id
  }

  const handleSessionTitle = (sid: string, title: string) => {
    setSessions((prev) => prev.map((s) => (s.id === sid ? { ...s, title } : s)))
  }

  const deleteSession = async (id: string) => {
    await api.deleteSession(id)
    setSessions((prev) => prev.filter((s) => s.id !== id))
    if (sessionId === id) setSessionId('')
  }

  const menuItems = [
    {
      type: 'group' as const,
      label: '会话',
      children: [
        { key: 'chat', icon: <MessageOutlined />, label: '当前对话' },
        { key: 'history', icon: <HistoryOutlined />, label: '历史会话' },
      ],
    },
    {
      type: 'group' as const,
      label: '能力管理',
      children: [
        { key: 'agents', icon: <UserOutlined />, label: '智能体管理' },
        { key: 'skills', icon: <ThunderboltOutlined />, label: '技能管理' },
        { key: 'tools', icon: <ApiOutlined />, label: '工具管理' },
      ],
    },
    {
      type: 'group' as const,
      label: '系统',
      children: [{ key: 'settings', icon: <SettingOutlined />, label: '系统设置' }],
    },
  ]

  const pageTitles: Record<string, string> = {
    chat: '当前对话',
    history: '历史会话',
    agents: '智能体管理',
    skills: '技能管理',
    tools: '工具管理',
    settings: '系统设置',
  }
  const currentSession = sessions.find((s) => s.id === sessionId)
  const topTitle = page === 'chat' ? currentSession?.title || '新对话' : pageTitles[page]

  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column', background: token.colorBgLayout, color: token.colorText }}>
      {/* 顶部薄条 */}
      <div
        style={{
          height: 52,
          display: 'flex',
          flexShrink: 0,
          borderBottom: `1px solid ${token.colorBorderSecondary}`,
          background: token.colorBgContainer,
        }}
      >
        <div
          style={{
            width: leftWidth,
            flexShrink: 0,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            padding: '0 16px',
            borderRight: `1px solid ${token.colorBorderSecondary}`,
            fontWeight: 700,
            fontSize: 15,
            overflow: 'hidden',
            whiteSpace: 'nowrap',
            transition: 'width 0.2s',
          }}
        >
          <span style={{ color: token.colorPrimary, fontSize: 18 }}>◈</span>
          {!collapsed && <span>Fast Harness</span>}
        </div>
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: 10, padding: '0 16px' }}>
          <span style={{ fontSize: 14, fontWeight: 500 }}>{topTitle}</span>
          <Button
            type="text"
            size="small"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={() => setCollapsed(!collapsed)}
            style={{ marginLeft: 'auto' }}
          />
        </div>
      </div>

      {/* 主体 */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden' }}>
        <div
          style={{
            width: leftWidth,
            flexShrink: 0,
            borderRight: `1px solid ${token.colorBorderSecondary}`,
            background: token.colorBgContainer,
            overflowY: 'auto',
            transition: 'width 0.2s',
          }}
        >
          {!collapsed && (
            <Menu
              mode="inline"
              selectedKeys={[page]}
              onClick={({ key }) => {
                setPage(key)
                // 切到历史会话页时重新拉取，以便看到异步生成的会话标题
                if (key === 'history' && agentId) {
                  api.listSessions(agentId).then(setSessions).catch(() => setSessions([]))
                }
              }}
              items={menuItems}
              style={{ background: 'transparent', borderInlineEnd: 'none' }}
            />
          )}
        </div>

        <div style={{ flex: 1, overflow: 'auto' }}>
          {/* ChatPage 始终挂载（display 切换），避免切页丢失执行中的渲染与 WebSocket */}
          <div style={{ display: page === 'chat' ? 'block' : 'none', height: '100%' }}>
            <ChatPage
              agentId={agentId}
              sessionId={sessionId}
              onAgentChange={handleAgentChange}
              onNewSession={newSession}
              onEnsureSession={ensureSession}
              onSessionTitle={handleSessionTitle}
            />
          </div>
          {page === 'history' && (
            <HistoryPage agentId={agentId} sessions={sessions} onResume={(id) => { setSessionId(id); setPage('chat') }} onDelete={deleteSession} />
          )}
          {page === 'agents' && <AgentPage />}
          {page === 'skills' && <SkillPage />}
          {page === 'tools' && <ToolPage />}
          {page === 'settings' && <SettingsPage themeMode={themeMode} onThemeChange={onThemeChange} />}
        </div>
      </div>
    </div>
  )
}
