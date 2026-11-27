import { useEffect, useRef } from 'react'
import { EditorView, basicSetup } from 'codemirror'
import { Compartment, EditorState } from '@codemirror/state'
import { python } from '@codemirror/lang-python'
import { javascript } from '@codemirror/lang-javascript'
import { markdown } from '@codemirror/lang-markdown'
import { json } from '@codemirror/lang-json'
import { html } from '@codemirror/lang-html'
import { css } from '@codemirror/lang-css'
import { xml } from '@codemirror/lang-xml'
import { yaml } from '@codemirror/lang-yaml'
import { oneDark } from '@codemirror/theme-one-dark'
import { theme } from 'antd'
import { isDarkColor } from '../utils'

// 语言 / 主题 用 compartment 动态重配
const langCompartment = new Compartment()
const themeCompartment = new Compartment()

/** 扩展名 -> CodeMirror 语言扩展（不支持的类型返回空，纯文本） */
function langExtension(ext: string) {
  switch (ext) {
    case 'py':
      return python()
    case 'js':
    case 'jsx':
      return javascript({ jsx: true })
    case 'ts':
    case 'tsx':
      return javascript({ jsx: true, typescript: true })
    case 'md':
      return markdown()
    case 'json':
      return json()
    case 'html':
      return html()
    case 'css':
      return css()
    case 'xml':
      return xml()
    case 'yaml':
    case 'yml':
      return yaml()
    default:
      return []
  }
}

interface Props {
  value: string
  language: string
  onChange: (v: string) => void
}

/** 代码编辑器（CodeMirror 6）：行号 + 语法高亮 + 深浅主题 */
export default function CodeEditor({ value, language, onChange }: Props) {
  const { token } = theme.useToken()
  const dark = isDarkColor(token.colorBgContainer)
  const containerRef = useRef<HTMLDivElement>(null)
  const viewRef = useRef<EditorView | null>(null)

  // 基础主题（背景/文字/行号栏对齐 antd 主题）
  const baseTheme = EditorView.theme({
    '&': { height: '100%', fontSize: '13px', backgroundColor: token.colorBgContainer, color: token.colorText },
    '.cm-scroller': { fontFamily: 'Consolas, "Courier New", monospace', lineHeight: '1.6', overflow: 'auto' },
    '.cm-gutters': { backgroundColor: token.colorFillQuaternary, color: token.colorTextTertiary, border: 'none' },
    '.cm-activeLine': { backgroundColor: token.colorFillQuaternary },
    '.cm-activeLineGutter': { backgroundColor: 'transparent' },
    '.cm-cursor': { borderLeftColor: token.colorPrimary },
    '.cm-selectionBackground': { backgroundColor: 'rgba(99,102,241,0.25)' },
  })

  // 创建编辑器（仅一次）
  useEffect(() => {
    if (!containerRef.current) return
    const view = new EditorView({
      parent: containerRef.current,
      state: EditorState.create({
        doc: value,
        extensions: [
          basicSetup,
          langCompartment.of(langExtension(language)),
          themeCompartment.of(dark ? oneDark : []),
          EditorView.lineWrapping,
          baseTheme,
          EditorView.updateListener.of((u) => {
            if (u.docChanged) onChange(u.state.doc.toString())
          }),
        ],
      }),
    })
    viewRef.current = view
    return () => {
      view.destroy()
      viewRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 语言切换
  useEffect(() => {
    viewRef.current?.dispatch({ effects: langCompartment.reconfigure(langExtension(language)) })
  }, [language])

  // 主题切换
  useEffect(() => {
    viewRef.current?.dispatch({ effects: themeCompartment.reconfigure(dark ? oneDark : []) })
  }, [dark])

  // 外部值同步（切换文件 / 模型写入刷新）
  useEffect(() => {
    const view = viewRef.current
    if (!view) return
    const current = view.state.doc.toString()
    if (value !== current) {
      view.dispatch({ changes: { from: 0, to: current.length, insert: value } })
    }
  }, [value])

  return <div ref={containerRef} style={{ height: '100%', overflow: 'hidden' }} />
}
