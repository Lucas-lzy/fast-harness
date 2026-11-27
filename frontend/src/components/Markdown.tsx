import { useEffect, useRef, useState } from 'react'
import { theme } from 'antd'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import 'katex/dist/katex.min.css'

/** 颜色亮度判断（用于 mermaid 深浅主题） */
function isDarkColor(hex: string): boolean {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex)
  if (!m) return false
  const n = parseInt(m[1], 16)
  const lum = (0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255
  return lum < 0.5
}

/** Mermaid 图表：按需动态加载 mermaid，渲染为 SVG */
function Mermaid({ code }: { code: string }) {
  const { token } = theme.useToken()
  const dark = isDarkColor(token.colorBgContainer)
  const [svg, setSvg] = useState('')
  const [error, setError] = useState('')
  const seqRef = useRef(0)

  useEffect(() => {
    let cancelled = false
    seqRef.current += 1
    const id = `mmd-${seqRef.current}`
    import('mermaid')
      .then((mod) => {
        const mermaid = mod.default
        mermaid.initialize({ startOnLoad: false, theme: dark ? 'dark' : 'default' })
        return mermaid.render(id, code)
      })
      .then(({ svg }) => {
        if (!cancelled) setSvg(svg)
      })
      .catch((e) => {
        if (!cancelled) setError(String(e))
      })
    return () => {
      cancelled = true
    }
  }, [code, dark])

  if (error) {
    return (
      <pre style={{ margin: '8px 0', whiteSpace: 'pre-wrap', color: '#ef4444', fontSize: 12 }}>
        {code}
      </pre>
    )
  }
  return <div style={{ overflowX: 'auto', margin: '8px 0' }} dangerouslySetInnerHTML={{ __html: svg }} />
}

/** 统一 markdown 渲染：GFM + 数学公式(KaTeX) + Mermaid 图表，标题与正文同字号 */
export default function Markdown({ children }: { children: string }) {
  return (
    <div className="md-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          // 去掉默认 <pre> 包装，交给 code 自行决定（避免 mermaid 被套进 pre）
          pre: ({ children }) => <>{children}</>,
          code: ({ className, children }) => {
            const match = /language-(\w+)/.exec(className || '')
            const text = String(children).replace(/\n$/, '')
            if (match && match[1] === 'mermaid') {
              return <Mermaid code={text} />
            }
            if (match) {
              return (
                <pre>
                  <code className={className}>{children}</code>
                </pre>
              )
            }
            return <code>{children}</code>
          },
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  )
}
