"""文档读写：markitdown 读转 markdown；按扩展名分类型写。"""

from __future__ import annotations

from pathlib import Path

from markitdown import MarkItDown

# 文本类扩展名：直接按文本读写
_TEXT_EXTS = {".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml", ".html", ".htm", ".log", ".py"}

# markitdown 实例（读文档转 markdown）
_md = MarkItDown()


def read_file(path: str) -> str:
    """读取文件，返回 markdown 文本。

    参数:
        path: 文件路径。文本类直接读；其它类型用 markitdown 转换。

    返回:
        markdown 文本内容。
    """
    ext = Path(path).suffix.lower()
    if ext in _TEXT_EXTS:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    return _md.convert(path).text_content


def write_file(path: str, content: str) -> None:
    """按扩展名分派写入文件。

    参数:
        path: 目标文件路径。
        content: 文本内容（docx/pdf/pptx/xlsx 会据此生成对应格式文件）。
    """
    ext = Path(path).suffix.lower()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if ext in _TEXT_EXTS:
        Path(path).write_text(content, encoding="utf-8")
    elif ext == ".docx":
        _write_docx(path, content)
    elif ext == ".pdf":
        _write_pdf(path, content)
    elif ext == ".xlsx":
        _write_xlsx(path, content)
    elif ext == ".pptx":
        _write_pptx(path, content)
    else:
        # 未知类型按文本写
        Path(path).write_text(content, encoding="utf-8")


def _write_docx(path: str, content: str) -> None:
    """写 Word 文档：每行一个段落。"""
    from docx import Document

    doc = Document()
    for line in content.splitlines():
        doc.add_paragraph(line)
    doc.save(path)


def _write_pdf(path: str, content: str) -> None:
    """写 PDF：每行一个段落。"""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(path, pagesize=A4)
    y = 780
    for line in content.splitlines():
        c.drawString(40, y, line)
        y -= 16
        if y < 40:
            c.showPage()
            y = 780
    c.save()


def _write_xlsx(path: str, content: str) -> None:
    """写 Excel：每行按逗号拆成多个单元格。"""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    for line in content.splitlines():
        ws.append([cell.strip() for cell in line.split(",")])
    wb.save(path)


def _write_pptx(path: str, content: str) -> None:
    """写 PPT：每行作为一页幻灯片的标题。"""
    from pptx import Presentation

    prs = Presentation()
    for line in content.splitlines():
        slide = prs.slides.add_slide(prs.slide_layouts[1])  # 标题+内容布局
        slide.shapes.title.text = line
    prs.save(path)
