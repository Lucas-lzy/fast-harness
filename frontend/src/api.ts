// 后端 REST 简单封装（同源，相对路径 /api）

/** 单个模型配置 */
export interface ModelConfig {
  base_url: string
  api_key: string
  model: string
}

/** 模型组 */
export interface ModelGroup {
  id: string
  name: string
  enabled: boolean
  vlm: ModelConfig
  fast: ModelConfig
  pro: ModelConfig
}

/** Lead agent */
export interface LeadAgent {
  id: string
  name: string
  description: string
  workspace: string
  authorized_dirs: string[]
  model_group_id: string
  enabled_skill_ids: string[]
  authorized_mcp_tools: string[]
  agent_md: string
  soul_md: string
  profile_md: string
  memory_md: string
  updated_at: string
  is_builtin: boolean
}

/** Skill */
export interface Skill {
  id: string
  name: string
  description: string
  instructions: string
  params: Record<string, unknown>
  author: string
  version: string
  scripts_dir: string
  authorized_lead_agent_ids: string[]
  enabled: boolean
}

/** MCP server */
export interface MCPServer {
  id: string
  name: string
  transport: string
  config: Record<string, unknown>
  enabled: boolean
}

/** 会话 */
export interface Session {
  id: string
  lead_agent_id: string
  title: string
  messages: { role: string; content: string; tool_calls?: { id: string; function: { name: string; arguments: string } }[]; tool_call_id?: string }[]
  status: string
  updated_at: string
}

/** 通用请求封装 */
async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!r.ok) {
    throw new Error(await r.text())
  }
  return r.json()
}

export const api = {
  // 模型组
  listModelGroups: () => request<ModelGroup[]>('GET', '/api/model-groups'),
  createModelGroup: (g: ModelGroup) => request<ModelGroup>('POST', '/api/model-groups', g),
  updateModelGroup: (g: ModelGroup) => request<ModelGroup>('PUT', `/api/model-groups/${g.id}`, g),
  deleteModelGroup: (id: string) => request<{ ok: boolean }>('DELETE', `/api/model-groups/${id}`),
  enableModelGroup: (id: string) => request<{ ok: boolean }>('POST', `/api/model-groups/${id}/enable`),
  // Lead agent
  listLeadAgents: () => request<LeadAgent[]>('GET', '/api/lead-agents'),
  createLeadAgent: (a: LeadAgent) => request<LeadAgent>('POST', '/api/lead-agents', a),
  getLeadAgent: (id: string) => request<LeadAgent>('GET', `/api/lead-agents/${id}`),
  updateLeadAgent: (a: LeadAgent) => request<LeadAgent>('PUT', `/api/lead-agents/${a.id}`, a),
  deleteLeadAgent: (id: string) => request<{ ok: boolean }>('DELETE', `/api/lead-agents/${id}`),
  // 会话
  listSessions: (leadAgentId: string) => request<Session[]>('GET', `/api/sessions?lead_agent_id=${leadAgentId}`),
  createSession: (leadAgentId: string) => request<Session>('POST', '/api/sessions', { lead_agent_id: leadAgentId }),
  getSession: (id: string) => request<Session>('GET', `/api/sessions/${id}`),
  deleteSession: (id: string) => request<{ ok: boolean }>('DELETE', `/api/sessions/${id}`),
  // Skill
  listSkills: () => request<Skill[]>('GET', '/api/skills'),
  createSkill: (s: Skill) => request<Skill>('POST', '/api/skills', s),
  getSkill: (id: string) => request<Skill>('GET', `/api/skills/${id}`),
  updateSkill: (s: Skill) => request<Skill>('PUT', `/api/skills/${s.id}`, s),
  deleteSkill: (id: string) => request<{ ok: boolean }>('DELETE', `/api/skills/${id}`),
  publishSkill: (id: string, authorizedLeadAgentIds: string[]) =>
    request<{ ok: boolean }>('POST', `/api/skills/${id}/publish`, { authorized_lead_agent_ids: authorizedLeadAgentIds }),
  generateSkill: (name: string, description: string) => request<{ instructions: string }>('POST', '/api/skills/generate', { name, description }),
  importSkill: (packageDir: string) => request<Skill>('POST', '/api/skills/import', { package_dir: packageDir }),
  listSkillFiles: (id: string) => request<{ path: string; is_dir: boolean }[]>('GET', `/api/skills/${id}/files`),
  readSkillFile: (id: string, path: string) => request<{ content: string }>('GET', `/api/skills/${id}/file?path=${encodeURIComponent(path)}`),
  writeSkillFile: (id: string, path: string, content: string) => request<{ ok: boolean }>('POST', `/api/skills/${id}/file`, { path, content }),
  // MCP server
  listMcpServers: () => request<MCPServer[]>('GET', '/api/mcp-servers'),
  createMcpServer: (s: MCPServer) => request<MCPServer>('POST', '/api/mcp-servers', s),
  updateMcpServer: (s: MCPServer) => request<MCPServer>('PUT', `/api/mcp-servers/${s.id}`, s),
  deleteMcpServer: (id: string) => request<{ ok: boolean }>('DELETE', `/api/mcp-servers/${id}`),
  listMcpTools: (serverId: string) => request<{ name: string; description: string; parameters: unknown }[]>('GET', `/api/mcp-servers/${serverId}/tools`),
  callMcpTool: (serverId: string, toolName: string, args: Record<string, unknown>) =>
    request<{ result: string }>('POST', `/api/mcp-servers/${serverId}/call`, { tool_name: toolName, arguments: args }),
  // 系统设置
  getSettings: () => request<Record<string, string>>('GET', '/api/settings'),
  setSetting: (key: string, value: string) => request<{ ok: boolean }>('POST', '/api/settings', { key, value }),
  // 系统工具
  getSystemPaths: () => request<{ data_dir: string; agents_dir: string }>('GET', '/api/system/paths'),
  selectDirectory: () => request<{ path: string }>('POST', '/api/system/select-directory'),
}
