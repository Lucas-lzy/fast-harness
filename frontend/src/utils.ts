// 通用工具函数

/** 工具名 + 参数 -> 中文描述（用于「当前工具」轮播展示） */
export function describeTool(name: string, args: Record<string, unknown>): string {
  const op = (args?.operation as string | undefined) ?? ''
  switch (name) {
    case 'file': {
      const ops: Record<string, string> = { read: '读取文件', write: '写入文件', create: '创建文件', find: '查找文件', delete: '删除文件', rename: '重命名文件' }
      return ops[op] || '文件操作'
    }
    case 'directory': {
      const ops: Record<string, string> = { create: '创建目录', delete: '删除目录', rename: '重命名目录' }
      return ops[op] || '目录操作'
    }
    case 'python':
      return '执行 Python 代码'
    case 'cli':
      return '执行命令'
    case 'search':
      return '网络搜索'
    case 'browser':
      return '浏览器操作'
    case 'delegate':
      return `委派子任务（${args?.sub_agent ?? ''}）`
    case 'ask':
      return '向用户提问'
    case 'remember':
      return '更新记忆'
    default:
      return `调用工具 ${name}`
  }
}

/** 支持编辑/预览的文件扩展名 */
export const SUPPORTED_EXTS = ['md', 'txt', 'py', 'js', 'ts', 'jsx', 'tsx', 'json', 'yaml', 'yml', 'html', 'css', 'sh', 'bat', 'xml', 'ini', 'conf']

/** 判断文件是否为支持的类型 */
export function isSupportedFile(path: string): boolean {
  const ext = path.split('.').pop()?.toLowerCase() ?? ''
  return SUPPORTED_EXTS.includes(ext)
}

/** 取文件扩展名（小写） */
export function extOf(path: string): string {
  return path.split('.').pop()?.toLowerCase() ?? ''
}

/** 是否为 markdown 文件 */
export function isMarkdown(path: string): boolean {
  return extOf(path) === 'md'
}

/** 判断颜色是否偏暗（用于深浅主题自适应） */
export function isDarkColor(hex: string): boolean {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex)
  if (!m) return false
  const n = parseInt(m[1], 16)
  const lum = (0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255
  return lum < 0.5
}
