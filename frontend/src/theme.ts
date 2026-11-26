import { theme } from 'antd'
import type { ThemeConfig } from 'antd'

// 深浅主题共用的基础 token：现代简洁风（圆角 + 精致中性配色）
const baseToken = {
  colorPrimary: '#6366f1',
  borderRadius: 10,
  borderRadiusLG: 14,
  fontSize: 14,
  fontFamily: `-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif`,
}

/** 深色主题（默认） */
export const darkTheme: ThemeConfig = {
  algorithm: theme.darkAlgorithm,
  token: {
    ...baseToken,
    colorBgLayout: '#0b0e14',
    colorBgContainer: '#141824',
    colorBgElevated: '#1a2030',
    colorBorder: '#242b3a',
    colorBorderSecondary: '#1e2532',
  },
}

/** 浅色主题 */
export const lightTheme: ThemeConfig = {
  algorithm: theme.defaultAlgorithm,
  token: {
    ...baseToken,
    colorBgLayout: '#f5f6f8',
    colorBgContainer: '#ffffff',
    colorBorder: '#e7e9ee',
  },
}
