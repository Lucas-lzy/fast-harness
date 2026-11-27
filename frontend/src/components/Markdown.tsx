import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

/** 统一 markdown 渲染：GFM（表格/删除线/任务列表/自动链接等）+ 标题与正文同字号（样式见 index.css .md-body） */
export default function Markdown({ children }: { children: string }) {
  return (
    <div className="md-body">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  )
}
