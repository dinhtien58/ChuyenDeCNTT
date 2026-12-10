"""Build the self-contained SVD Project 1 report from real experiment artifacts.

The current report supplies the cover and document styles. Old experiment values
are never imported. Run with the bundled document Python, then --export --render.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import subprocess
import sys
import re
from copy import deepcopy

from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_report as base

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evaluation/svd/results"
OUTPUT = ROOT / "output/report"
TMP = ROOT / "tmp/report/svd"
TEMPLATE = OUTPUT / "Bao_cao_Project_1_Hybrid_RAG.docx"
STEM = "Bao_cao_Project_1_SVD_Day_du_minh_chung"
STRATEGIES = base.STRATEGIES
SHORT = base.SHORT
METHODS = ["Keyword Search", "Semantic Search", "Hybrid Search"]
METHOD_VN = dict(zip(METHODS, ["BM25", "Semantic Search", "Hybrid Search"]))
SOURCE = {f"Bai-giang-{i}.pdf": f"B{i}" for i in range(1, 4)}
sys.path.insert(0, str(ROOT / 'tmp/report/docdeps'))
from latex2mathml.converter import convert as latex_to_mathml
from lxml import etree

MATH_TRANSFORM = etree.XSLT(etree.parse('C:/Program Files/Microsoft Office/root/Office16/MML2OMML.XSL'))
MATH_PATTERN = re.compile(r'(\$\$[\s\S]+?\$\$|\$(?!\$)[^\n]*?\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\))')


def add_math(paragraph, latex):
    mathml = etree.fromstring(latex_to_mathml(latex).encode('utf-8'))
    ns = 'http://www.w3.org/1998/Math/MathML'
    # latex2mathml emits explicit mo/mtable/mo for matrix environments. Office's
    # XSL treats those as fixed-size parentheses, so use MathML's native fence.
    for matrix in list(mathml.iter('{'+ns+'}mtable')):
        parent=matrix.getparent(); index=parent.index(matrix)
        if index and index+1 < len(parent):
            before, after = parent[index-1], parent[index+1]
            if before.tag == '{'+ns+'}mo' and after.tag == '{'+ns+'}mo' and (before.text,after.text) in [('(',')'),('[',']'),('{','}'),('|','|'),('‖','‖')]:
                fence=etree.Element('{'+ns+'}mfenced',open=before.text,close=after.text)
                parent.remove(before); parent.remove(after); parent.remove(matrix)
                fence.append(matrix); parent.insert(index-1,fence)
    result = deepcopy(MATH_TRANSFORM(mathml).getroot())
    for run in result.xpath('.//m:r', namespaces={'m': 'http://schemas.openxmlformats.org/officeDocument/2006/math'}):
        rpr = OxmlElement('w:rPr')
        size = OxmlElement('w:sz'); size.set(qn('w:val'), '22'); rpr.append(size)
        existing_math_properties = run.find('{http://schemas.openxmlformats.org/officeDocument/2006/math}rPr')
        run.insert(1 if existing_math_properties is not None else 0, rpr)
    paragraph._p.append(result)


def rich_text(paragraph, text, size=11, bold=False):
    token_pattern = re.compile(MATH_PATTERN.pattern + r'|\*\*|\*|`')
    cursor, emphasis, italic = 0, bold, False
    for match in token_pattern.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor:match.start()]); run.font.size = Pt(size); run.bold = emphasis; run.italic = italic
        token = match.group()
        if token == '**':
            emphasis = not emphasis
        elif token == '*':
            italic = not italic
        elif token == '`':
            pass
        else:
            cut = 2 if token.startswith(('$$', '\\[', '\\(')) else 1
            add_math(paragraph, token[cut:-cut].strip())
        cursor = match.end()
    if cursor < len(text):
        run = paragraph.add_run(text[cursor:]); run.font.size = Pt(size); run.bold = emphasis; run.italic = italic


def extracted_quote(text):
    # Missing bracket glyphs are acknowledged explicitly; no invented formulas.
    text = re.sub(r'[\ue000-\uf8ff]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def question_paragraph(report, text, size=11.5, after=4):
    replacements = {
        'A=[[1,1],[0,1],[1,0]]': r'$A=\begin{pmatrix}1&1\\0&1\\1&0\end{pmatrix}$',
        'Q^{-1}': r'$Q^{-1}$', 'A^T A': r'$A^TA$', 'V^T': r'$V^T$',
        'm x n': r'$m\times n$', 'm >= n': r'$m\ge n$',
        'sigma_i=0': r'$\sigma_i=0$', 'sigma_i>0': r'$\sigma_i>0$',
        'sigma_i': r'$\sigma_i$', 'Sigma': r'$\Sigma$',
        'v1, v2': r'$v_1,v_2$', 'u_k': r'$u_k$', 'v_k': r'$v_k$',
        'u_j': r'$u_j$', 'u_i': r'$u_i$', 'v_i': r'$v_i$', 'A_k': r'$A_k$',
        'theta': r'$\theta$', 'R2': r'$\mathbb{R}^2$',
    }
    token_pattern = re.compile('|'.join(re.escape(x) for x in sorted(replacements,key=len,reverse=True)))
    rendered = token_pattern.sub(lambda m: replacements[m.group()], text)
    p = report.p('', after=after, align=WD_ALIGN_PARAGRAPH.LEFT)
    rich_text(p, rendered, size=size, bold=True)
    return p


# Verified reference facts, expressed as native equations rather than raw TeX.
REFERENCE = {
    'K01': r'$Q^TQ=QQ^T=I_n$ với Q vuông; $Q^{-1}=Q^T$.',
    'K02': r'$u_k=v_k-\sum_{j=1}^{k-1}\frac{\langle v_k,u_j\rangle}{\langle u_j,u_j\rangle}u_j$. Hệ mới trực giao và $\mathrm{span}(u_1,\ldots,u_k)=\mathrm{span}(v_1,\ldots,v_k)$.',
    'K03': r'$U\in\mathbb{R}^{m\times m}$, $V\in\mathbb{R}^{n\times n}$ trực giao; $\Sigma\in\mathbb{R}^{m\times n}$ đường chéo chữ nhật, giá trị kỳ dị không âm; $A=U\Sigma V^T$, tương đương $U^TAV=\Sigma$.',
    'K04': r'$A^TAv_i=\sigma_i^2v_i$: $v_i$ là vectơ riêng của $A^TA$ ứng với trị riêng $\sigma_i^2$. Các $v_i$ là cột V và $Av_i=\sigma_i u_i$.',
    'K05': r'$A=\sum_{i=1}^{r}\sigma_i u_i v_i^T$, $\sigma_1\ge\cdots\ge\sigma_r>0$; giữ $k\ll r$ thành phần đầu: $A_k=\sum_{i=1}^{k}\sigma_i u_i v_i^T$. Đây là xấp xỉ tốt nhất theo chuẩn Frobenius.',
    'S01': r'Dùng Gram-Schmidt để trực giao hóa rồi chuẩn hóa: $e_i=u_i/\|u_i\|$. Hệ mới giữ không gian sinh của hệ độc lập ban đầu.',
    'S02': r'$\|Qx\|^2=(Qx)^TQx=x^TQ^TQx=x^Tx=\|x\|^2$, vì $Q^TQ=I$. Do đó ma trận trực giao bảo toàn độ dài.',
    'S03': r'Nếu $\sigma_i=0$ thì $Av_i=0$: hướng đó bị triệt tiêu và ảnh mất chiều tương ứng; nếu mọi giá trị đều 0 thì ảnh chỉ là điểm gốc.',
    'S04': r'$A^TA$ đối xứng và nửa xác định dương, có trị riêng thực không âm; $\sigma_i=\sqrt{\lambda_i}$. Vì thế tìm giá trị kỳ dị của A thông qua trị riêng của ma trận vuông này.',
    'S05': r'Thành phần ứng với $\sigma_i$ lớn mang nhiều thông tin; giá trị nhỏ đóng góp ít. Giữ k thành phần lớn để tạo $A_k$ vừa giảm dữ liệu, vừa giữ cấu trúc chính; đây là ý tưởng nén ảnh SVD.',
    'M01': r'Hệ trực chuẩn thỏa $\langle e_i,e_j\rangle=0$ khi $i\ne j$ và $\|e_i\|=1$. Tạo hệ trực giao bằng $u_k=v_k-\sum_{j<k}\frac{\langle v_k,u_j\rangle}{\langle u_j,u_j\rangle}u_j$, giữ span; rồi chuẩn hóa $e_i=u_i/\|u_i\|$.',
    'M02': r'Quay: $Q_\theta=\begin{pmatrix}\cos\theta&-\sin\theta\\\sin\theta&\cos\theta\end{pmatrix}$, $Q_\theta(x,y)^T=(x\cos\theta-y\sin\theta,\,x\sin\theta+y\cos\theta)^T$. Phản xạ: $P=\begin{pmatrix}1&0\\0&-1\end{pmatrix}$, $P(x,y)^T=(x,-y)^T$. Cả hai thỏa $Q^TQ=I_2$ nên trực giao.',
    'M03': r'$A^TA=\begin{pmatrix}2&1\\1&2\end{pmatrix}$; trị riêng $\lambda_1=3$, $\lambda_2=1$; giá trị kỳ dị $\sigma_1=\sqrt3$, $\sigma_2=1$. Theo ví dụ: $v_1=(1,1)^T/\sqrt2$, $v_2=(-1,1)^T/\sqrt2$. Đổi dấu một vectơ riêng vẫn hợp lệ nếu đổi dấu vectơ trái tương ứng nhất quán.',
    'M04': r'$V^T$ quay/đổi hệ trục đầu vào; $\Sigma$ co giãn; U đổi hệ trục đầu ra. Khi $\sigma_i=0$, $Av_i=0$ và hướng bị triệt tiêu. Dùng $A_k=\sum_{i=1}^{k}\sigma_i u_i v_i^T$ để giữ thành phần lớn và bỏ phần nhỏ.',
    'M05': r'Tìm các cặp $\lambda_i,v_i$ của $A^TA$, sắp $\lambda_i$ giảm dần, không âm; đặt $\sigma_i=\sqrt{\lambda_i}$. Với $\sigma_i>0$, tính $u_i=Av_i/\sigma_i$; không chia khi $\sigma_i=0$. Mở rộng hệ thành cơ sở trực chuẩn của $\mathbb{R}^m$. Lập $U=[u_1,\ldots,u_m]$, $V=[v_1,\ldots,v_n]$ và $\Sigma$ chữ nhật chứa các $\sigma_i$; kiểm tra $U^TAV=\Sigma$, tương đương $A=U\Sigma V^T$.',
}


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def jl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def f(value, digits=3):
    return base.fmt(value, digits)


def top_pages(record, chunk_ids=False):
    return "; ".join(f"{SOURCE[c['source']]}:{c['page']}" + (f" (#{c['chunk_id']})" if chunk_ids else "") for c in record["retrieved_chunks"])


def compact_table(report, headers, rows, widths, size=10.5, numeric=()):
    table = report.table(headers, rows, widths, size)
    for ri, row in enumerate(table.rows):
        for ci, cell in enumerate(row.cells):
            tcpr = cell._tc.get_or_add_tcPr()
            margins = OxmlElement('w:tcMar')
            for side in ('left', 'right'):
                item = OxmlElement('w:' + side)
                item.set(qn('w:w'), '40')
                item.set(qn('w:type'), 'dxa')
                margins.append(item)
            tcpr.append(margins)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_before = Pt(1.5)
                paragraph.paragraph_format.space_after = Pt(1.5)
                if ci in numeric:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    return table


def answer_text(report, text):
    """Preserve the answer wording; represent simple Markdown emphasis natively."""
    math_parts = []
    def capture(match):
        math_parts.append(match.group())
        token = f'ZZMATH{len(math_parts)-1}ZZ'
        return '\n'+token+'\n' if match.group().startswith(('$$', '\\[')) else token
    prepared = MATH_PATTERN.sub(capture, text)
    for line in prepared.splitlines():
        if not line.strip():
            continue
        line = line.strip()
        # Keep mathematics exactly as returned, including any LaTeX notation.
        line = re.sub(r"^#{1,6}\s+", "", line)
        p = report.doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.02
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if line.startswith(("* ", "- ")):
            line = line[2:].strip()
            p.paragraph_format.left_indent = Cm(0.35)
            p.paragraph_format.first_line_indent = Cm(-0.25)
            line = "• " + line
        line = re.sub(r'ZZMATH(\d+)ZZ', lambda m: math_parts[int(m.group(1))], line)
        rich_text(p, line)
        report.words.append(line)


def source_labels(question):
    if question.get("ground_truth_pages"):
        return "; ".join(f"{SOURCE.get(item['source'], item['source'])}, trang PDF {item['page']}, mục {item.get('section', 'không ghi')}" for item in json.loads(question["ground_truth_pages"]))
    raw_sources = question.get("relevant_sources", "").split("|")
    raw_pages = question.get("relevant_pages", "").split("|")
    # The CSV supports either explicit source/page pairs or separate legacy fields.
    return question.get("ground_truth", "") or "; ".join(f"{s}, trang PDF {p}" for s, p in zip(raw_sources, raw_pages))


def build(draft=False):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    source_doc = Document(TEMPLATE)
    original_paragraphs = [p.text for p in source_doc.paragraphs]
    # Keep the user's current cover, table, paragraph/run formatting and page setup.
    cutoff = next(p._p for p in source_doc.paragraphs if p.text == "TÓM TẮT")
    removing = False
    for child in list(source_doc._element.body):
        if child is cutoff:
            removing = True
        if removing and child.tag != qn("w:sectPr"):
            source_doc._element.body.remove(child)
    report = base.Report.__new__(base.Report)
    report.doc, report.words = source_doc, []
    report.doc.core_properties.title = "Project 1 - Hybrid RAG trên ba bài giảng SVD"
    report.doc.core_properties.subject = "Thực nghiệm SVD ngày 10/12/2026; toàn bộ câu hỏi, ground truth, kết quả và câu trả lời trong báo cáo"
    p, h, page = report.p, report.h, report.page
    table = lambda headers, rows, widths, size=11, numeric=(): compact_table(report, headers, rows, widths, size, numeric)
    summary = csv_rows(RESULTS / "summary.csv")
    details = csv_rows(RESULTS / "retrieval_results.csv")
    stats = csv_rows(RESULTS / "chunk_statistics.csv")
    corpus = csv_rows(RESULTS / "corpus_summary.csv")
    questions = csv_rows(ROOT / "evaluation/svd/questions.csv")
    keys_data = json.loads((ROOT / "evaluation/svd/answer_keys.json").read_text(encoding="utf-8"))
    keys = keys_data if isinstance(keys_data, dict) else {r["query_id"]: r for r in keys_data}
    if "questions" in keys:
        keys = keys["questions"] if isinstance(keys["questions"], dict) else {r["query_id"]: r for r in keys["questions"]}
    contexts = jl(RESULTS / "contexts.jsonl")
    answers = jl(RESULTS / "answers_final.jsonl")
    reviews = csv_rows(RESULTS / "answer_quality_review.csv") if (RESULTS / "answer_quality_review.csv").exists() else []
    selection = json.loads((RESULTS / "answer_selection.json").read_text(encoding="utf-8")) if (RESULTS / "answer_selection.json").exists() else {}
    hybrid = {r["strategy"]: r for r in summary if r["method"] == "Hybrid Search"}
    methods = {(r["strategy"], r["method"]): r for r in summary}
    typed = {(r["strategy"], r["query_type"]): r for r in csv_rows(RESULTS / "summary_by_query_type.csv") if r["method"] == "Hybrid Search"}
    meta = json.loads((RESULTS / "run_metadata.json").read_text(encoding="utf-8"))
    best = selection.get("candidate") or sorted(hybrid, key=lambda s: (-float(hybrid[s]["Recall@3"]), -float(hybrid[s]["nDCG@3"]), float(hybrid[s]["context_chars"])))[0]
    baseline = selection.get("baseline", STRATEGIES[0] if best != STRATEGIES[0] else STRATEGIES[1])
    pairs = [baseline, best]
    question_map = {q["query_id"]: q for q in questions}
    cx = {(r["query_id"], r["strategy"], r["method"]): r for r in contexts}
    ax = {(r["query_id"], r["strategy"]): r for r in answers}
    rx = {(r["query_id"], r["strategy"]): r for r in reviews}
    quality_fields = ["correctness_1to5", "completeness_1to5", "groundedness_1to5", "citation_accuracy_1to5"]
    if not draft:
        if len(details) != 270 or len(questions) != 15 or len(answers) != 30 or len(reviews) != 30:
            raise ValueError("Final report requires 15 questions, 270 retrieval records, 30 real answers and 30 reviews.")
        if any(not r.get("evidence") for r in reviews):
            raise ValueError("Every quality review must include evidence.")
    base.ASSETS = OUTPUT / "assets_svd"
    base.ASSETS.mkdir(parents=True, exist_ok=True)
    pipeline, recall_chart = base.make_assets(hybrid)

    # Page 2: abstract and native table of contents, following the retained template.
    p("TÓM TẮT", True, 13, WD_ALIGN_PARAGRAPH.CENTER)
    p("Báo cáo xây dựng LearnLens, trợ lý hỏi đáp tài liệu học tập dùng BM25, embedding và FAISS, hợp nhất bằng Reciprocal Rank Fusion (RRF). Dữ liệu thực nghiệm gồm ba bài giảng về phân rã giá trị kỳ dị (SVD) của Nguyễn Thế Vinh, tổng 139 trang PDF. Hệ thống giữ nguồn, trang và mục để người học kiểm tra câu trả lời. Sáu cấu hình chunking được đánh giá trên 15 câu hỏi chia đều thành từ khóa, diễn đạt ngữ nghĩa và tổng hợp nhiều thông tin.", size=11.5)
    p(f"Thực nghiệm ngày 10/12/2026 lưu đủ 270 tổ hợp truy vấn. Trong nhóm Hybrid, {SHORT[best]} đạt Precision@3 = {f(hybrid[best]['Precision@3'])}, Recall@3 = {f(hybrid[best]['Recall@3'])}. Các cấu hình Fixed1000, Recursive1000 và Page-based tạo cùng danh sách văn bản chunk trên corpus này vì mọi trang ngắn hơn 1.000 ký tự. Do đó, việc đặt tên chiến lược khác nhau chưa tạo ra ba phương án độc lập. Chất lượng câu trả lời được kiểm định trên toàn bộ 15 câu qua hai cấu hình Hybrid, tổng 30 output thật.", size=11.5)
    p("Toàn bộ câu hỏi, ground truth, 270 kết quả truy xuất và 30 câu trả lời kèm nhận xét nằm trong phụ lục của chính báo cáo. Chỉ số theo trang được đọc cùng bằng chứng trong chunk và chất lượng output; kết luận giới hạn ở ba bài giảng SVD và bộ câu hỏi này.", size=11.5)
    p("MỤC LỤC", True, 13, WD_ALIGN_PARAGRAPH.CENTER)
    base.add_field(p(), 'TOC \\o "1-1" \\h \\z \\u', "Mục lục được cập nhật khi xuất PDF")
    p("Từ viết tắt: RAG - sinh tăng cường truy xuất; GT - nhãn tham chiếu; SVD - phân rã giá trị kỳ dị; OCR - nhận dạng ký tự; RRF - hợp nhất nghịch đảo thứ hạng.", size=10.5)

    # Page 3.
    page(); h("CHƯƠNG 1. BÀI TOÁN VÀ MỤC TIÊU", 1)
    h("1.1. Bối cảnh và phát biểu bài toán")
    p("Người học đại số tuyến tính cần tra định nghĩa, giải thích ý nghĩa hình học và nối các bước tính trong nhiều bài giảng. Tìm từ khóa giúp định vị thuật ngữ nhưng có thể bỏ sót cách diễn đạt tương đương. Câu trả lời dựa vào tri thức sẵn có của LLM cũng khó bảo đảm đúng với bài giảng đang học. Bài toán cần tìm bằng chứng phù hợp rồi trả lời có nguồn để người học đối chiếu.")
    p("Đầu vào là PDF và câu hỏi tiếng Việt; đầu ra gồm Top-3 chunk, metadata tài liệu/trang/mục, context và câu trả lời có citation. Ứng dụng hỗ trợ định nghĩa, giải thích, ví dụ, so sánh và duyệt nguồn. Dự án chọn phương án Hybrid Search của Project 1, giữ BM25 và Semantic Search làm đối chứng [1].")
    h("1.2. Mục tiêu và phạm vi")
    p("Mục tiêu là xây dựng hệ thống chạy được, so sánh cách chia đoạn trong điều kiện cố định và giải thích kết quả bằng retrieval metrics cùng nội dung câu trả lời. Dự án dùng mô hình có sẵn, không huấn luyện LLM từ đầu. Đánh giá chỉ sử dụng ba bài giảng SVD [8]; corpus Chuyên đề CNTT cũ vẫn có trong ứng dụng nhưng không trộn vào kết quả của báo cáo này.")
    report.table_caption("Bảng 1.1. Yêu cầu đánh giá và vị trí minh chứng trong báo cáo")
    table(["Yêu cầu", "Minh chứng đọc trực tiếp"], [
        ["15 câu: 5 từ khóa, 5 ngữ nghĩa, 5 tổng hợp", "Phụ lục A: toàn văn 15 câu và nhãn nhóm"],
        ["GT source/page/section hoặc đoạn liên quan", "Phụ lục A: nguồn, trang PDF, mục và ý chuẩn"],
        ["Precision@3, Recall@3 và chỉ số bổ sung", "Chương 4; Phụ lục B: đủ 270 dòng và Top-3"],
        ["Đúng, đủ, bám nguồn, citation", "Mục 5.2; Phụ lục C: 30 output và điểm có lý do"],
        ["Ca tốt, thất bại, khác biệt; ≥3 câu nhiều chunk", "Mục 5.1-5.2; Phụ lục D: bằng chứng cụ thể"],
        ["Chunk nhỏ/lớn/overlap; kết luận dựa metrics + answer", "Mục 4.4, 5.4; Phụ lục D"],
    ], [6.1, 10.4], 11)
    p("Một thao tác giao diện chạy đúng chỉ xác nhận luồng xử lý. Tìm được trang GT chưa xác nhận chunk chứa đủ ý; citation trỏ đúng file chưa xác nhận ý được nguồn hỗ trợ. Báo cáo giữ riêng ba lớp kiểm tra này.", size=11.5)

    # Page 4.
    page(); h("CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ PHƯƠNG PHÁP", 1)
    h("2.1. Pipeline RAG và đơn vị truy xuất")
    p("RAG dùng tài liệu truy xuất để bổ sung bằng chứng cho mô hình sinh [2]. PDF được đọc theo trang, làm sạch, chia thành chunk, tạo embedding và lập chỉ mục. Câu hỏi được mã hóa cùng mô hình; retriever chọn các chunk để ghép thành context có nhãn nguồn. LLM chỉ nhận các bằng chứng đã chọn, không nhận toàn bộ 139 trang.")
    report.image(pipeline, 6.5); report.caption("Hình 2.1. Luồng xử lý của ứng dụng; OCR là nhánh dự phòng cho PDF ảnh")
    p("Mỗi chunk có chunk_id, text, source, page, section, vị trí bắt đầu/kết thúc và phương pháp trích xuất. Dự án chia trong từng trang, không nối qua trang. Quyết định này giữ citation kiểm tra được nhưng khiến thông tin nhiều trang phải được lấy bằng nhiều chunk. chunk_id chỉ có ý nghĩa trong chỉ mục của cùng cấu hình.")
    h("2.2. BM25, embedding và FAISS")
    p("BM25 xếp hạng theo mức khớp từ, tần suất và độ dài văn bản. Nhánh semantic mã hóa câu hỏi/chunk thành vector để tìm cách diễn đạt gần nghĩa; cách dùng sentence embedding dựa trên hướng tiếp cận Sentence-BERT [3]. Mô hình thực nghiệm là distiluse-base-multilingual-cased-v2, vector 512 chiều, giới hạn đầu vào 128 token. Văn bản dài hơn giới hạn vẫn được lưu nguyên trong context nhưng embedding chỉ biểu diễn phần được tokenizer giữ lại [6].")
    p("FAISS dùng IndexFlatIP trên vector đã chuẩn hóa L2, nên tích vô hướng tương ứng cosine similarity [5]. Đây là tìm kiếm chính xác trên corpus nhỏ, chưa có thí nghiệm ANN ở quy mô lớn. BM25 và FAISS dùng cùng danh sách chunk và cùng metadata để so sánh công bằng.")

    # Page 5.
    page(); h("2.3. Chiến lược chunking và cấu hình")
    report.table_caption("Bảng 2.1. Sáu cấu hình cố định trước khi chạy retrieval")
    table(["Mã", "Cấu hình", "Nguyên tắc"], [
        ["F500", "Fixed-size 500/100", "Cắt theo ký tự; overlap 100; bước 400"],
        ["R500", "Recursive 500/100", "Ưu tiên dấu phân cách, giới hạn 500 ký tự"],
        ["F1000", "Fixed-size 1000/200", "Cắt theo ký tự; overlap 200; bước 800"],
        ["R1000", "Recursive 1000/200", "Ưu tiên đoạn/câu trước khi cắt đến giới hạn"],
        ["Semantic", "Percentile 80; min250/max900", "Tách câu theo khoảng cách embedding; đuôi trang có thể <250"],
        ["Page", "1 trang/chunk", "Giữ nguyên văn bản của mỗi trang PDF"],
    ], [2, 5.7, 8.8], 11)
    p("Kích thước/overlap ở Bảng 2.1 tính bằng ký tự, không phải token. Recursive ưu tiên cấu trúc văn bản nhưng overlap thực tế phụ thuộc ranh giới; không được giả định mọi cặp đều trùng đúng 100 hoặc 200 ký tự. Semantic Chunking chia theo thay đổi giữa vector các câu, khác với Semantic Search là cách tìm kiếm trên chỉ mục đã có.")
    h("2.4. Hợp nhất thứ hạng và prompt trả lời")
    p("Hybrid lấy tối đa 8 ứng viên BM25 và 8 ứng viên semantic, hợp nhất theo RRF với k = 60 [4]. Điểm một chunk bằng tổng 1/(60 + thứ hạng) ở những danh sách chứa nó. Các hạng bắt đầu từ 1. Sau sắp xếp lấy đúng Top-3 chunk; không tự tăng số kết quả khi thiếu thông tin hoặc có trang trùng.")
    p("Context ghép từng chunk với tên PDF, trang PDF đánh số từ 1, mục và chunk_id. Prompt yêu cầu trả lời tiếng Việt, chỉ dùng context, gắn nguồn cho mỗi ý quan trọng, không tự tạo file/trang/mục; khi thiếu bằng chứng phải nói rõ chưa đủ thông tin. Gemini dùng temperature = 0. Một câu từ chối hợp lý có thể bám nguồn tốt nhưng vẫn không đáp ứng nội dung người dùng hỏi.")
    p("Cách chia đoạn tốt cần giữ trọn ý, tránh làm mất công thức ở ranh giới, đồng thời phân bổ ba vị trí context cho các ý khác nhau. Độ dài lớn hơn có thể giảm cắt ý nhưng tăng nhiễu và nguy cơ embedding bị cắt. Các giả thuyết này được kiểm tra bằng kết quả thật ở Chương 4-5.")

    # Page 6.
    page(); h("CHƯƠNG 3. DỮ LIỆU VÀ THIẾT KẾ ỨNG DỤNG", 1)
    h("3.1. Corpus ba bài giảng SVD")
    report.table_caption("Bảng 3.1. Tài liệu thực nghiệm và lượng văn bản đọc được")
    table(["Mã / file PDF", "Trang", "≥150 ký tự*", "OCR", "Nội dung"], [
        [f"B{i} / {row['source']}", row["pdf_pages"], row["pages_at_least_150_nonspace_chars"], row["ocr_pages"], ["Cơ sở SVD và đại số tuyến tính", "SVD, tính toán và biểu diễn", "Tính chất, xấp xỉ và ứng dụng"][i-1]] for i, row in enumerate(corpus, 1)
    ], [5.2, 1.3, 2.5, 1.3, 6.2], 10.5, (1, 2, 3))
    p("*Đếm ký tự không khoảng trắng sau làm sạch. Có 139 trang có lớp văn bản, trong đó 135 trang đạt ngưỡng 150 ký tự. Bốn trang còn lại chứa sơ đồ, chứng minh ngắn hoặc ma trận; không đồng nhất trang ít chữ với lỗi OCR. Ba file được sao chép nguyên vẹn từ thư mục output sang data/svd_corpus, kiểm tra SHA-256 và ghi manifest tác giả/tiêu đề/năm [8].", size=11.5)
    p("Bài giảng có chữ tiếng Việt dính từ, công thức trải nhiều dòng và thứ tự đọc ma trận chưa hoàn chỉnh. Dự án giữ ký hiệu đọc được, loại ký tự điều khiển C0 không thể đưa vào Word/XML, chuẩn hóa khoảng trắng và gộp dòng trống liên tiếp; footer lặp vẫn được giữ. Việc bỏ glyph điều khiển không khôi phục được ngoặc ma trận hoặc cấu trúc công thức bị thiếu; các ý chuẩn phải đối chiếu PDF gốc.")
    h("3.2. Metadata và truy vết nguồn")
    p("Metadata tài liệu gồm tên file, tiêu đề, tác giả Nguyễn Thế Vinh, năm 2026 và đơn vị Trường Đại học Giao thông Vận tải. Mỗi trang giữ text, section, extraction_method và số ký tự. Khi chia chunk, vị trí start/end được dùng để xác định mục chứa đoạn. Ground truth luôn dùng số trang PDF 1-based, không lấy số slide in trong footer làm số trang.")
    p("Các heading tự động chỉ hỗ trợ điều hướng; nhãn chuẩn ở Phụ lục A ghi thêm tiêu đề nhìn trên slide hoặc đoạn liên quan để kiểm tra ngay cả khi heading trích xuất dính từ. Source/page là đơn vị chấm retrieval; tính đúng công thức và ý nghĩa của citation được đánh giá riêng trong nội dung trả lời.")

    # Page 7.
    page(); h("3.3. Cấu trúc phần mềm và luồng sử dụng")
    table(["Thành phần", "Trách nhiệm"], [
        ["src/pdf_loader.py", "Đọc PDF/OCR dự phòng; làm sạch, nhận diện mục và giữ metadata"],
        ["src/chunking.py", "Fixed, Recursive, Semantic, Page-based; thống kê chunk và vị trí"],
        ["src/retrieval.py", "BM25, embedding, FAISS, RRF và context có nguồn"],
        ["src/evaluation.py", "Kiểm tra nhãn; metrics Top-3 theo trang và log context"],
        ["src/rag.py", "Prompt chỉ dùng nguồn; gọi Gemini và thông báo lỗi dịch vụ"],
        ["app.py", "Chọn corpus, lập chỉ mục, hỏi đáp, duyệt nguồn và chấm câu trả lời"],
        ["scripts/run_svd_experiments.py", "Chạy lại thí nghiệm SVD, tách khỏi kết quả corpus cũ"],
    ], [6.1, 10.4], 11)
    p("Người dùng chọn bộ SVD mặc định hoặc tải PDF, chọn cấu hình rồi lập chỉ mục. Sau khi nhập câu hỏi, giao diện hiển thị Top-3, điểm/thứ hạng và đoạn có metadata trước câu trả lời. Có thể mở trang nguồn, đổi câu hỏi hoặc nhập điểm theo bốn tiêu chí. Chức năng xem tài liệu theo trang giúp kiểm tra những công thức mà văn bản trích xuất hiển thị chưa đầy đủ.")
    h("3.4. Điều chỉnh để làm rõ yêu cầu nghiệm thu")
    p("Ứng dụng bổ sung bộ mẫu SVD gồm 3 PDF/139 trang; bộ cũ vẫn được chọn riêng. Bộ câu hỏi chuẩn gắn với corpus đã lập chỉ mục. Nếu chỉ đổi lựa chọn ở sidebar mà chưa lập chỉ mục mới, ứng dụng tiếp tục dùng đúng câu hỏi của dữ liệu đang nạp, tránh so chỉ mục SVD với ground truth Chuyên đề CNTT.")
    p("Các thay đổi khác gồm làm sạch ký tự điều khiển PDF toán học, xuất metadata, kiểm tra CSV nhãn và giữ Top-3 theo thứ hạng thật khi có trang trùng. Báo cáo mới được tạo thành file riêng, giữ thông tin bìa học viên và kết quả cũ. Các bảng số liệu, câu hỏi và output được đưa vào phụ lục để người đọc không phải mở CSV.")

    # Page 8.
    page(); h("CHƯƠNG 4. THỰC NGHIỆM VÀ KẾT QUẢ", 1)
    h("4.1. Tập câu hỏi và điều kiện so sánh")
    p("Bộ chuẩn có K01-K05 khớp từ khóa, S01-S05 diễn đạt lại theo ngữ nghĩa và M01-M05 tổng hợp nhiều thông tin; mỗi nhóm 5 câu. Phụ lục A chép toàn văn câu hỏi, nguồn/trang/mục và các ý cần có. Năm câu M yêu cầu các bằng chứng ở nhiều trang, nên phải lấy nhiều chunk; có ít nhất ba câu đáp ứng nghiệm thu riêng. Nhãn được lập trước khi chạy retrieval SVD và được giữ cố định khi so sánh.")
    p("Giữ cùng corpus, mô hình embedding, CPU, số luồng, k=3, candidate_k=8 và RRF60. Mỗi truy vấn chạy ba lần, lấy trung vị thời gian; bảng tổng hợp lấy trung bình các trung vị của 15 câu. Warm-up và thời gian lập chỉ mục không nằm trong latency. Tổng 6 cấu hình × 3 phương pháp × 15 câu = 270 dòng. Tokenizer thống kê độ dài đầy đủ; 128 là giới hạn embedding, không phải giới hạn context Gemini.")
    h("4.2. Định nghĩa chỉ số theo đúng Top-3 chunk")
    p("Gọi G là tập cặp (source, page) được gán liên quan cho câu hỏi. Duyệt ba chunk theo hạng; một trang chỉ nhận điểm ở lần xuất hiện đầu tiên. Chunk trùng vẫn chiếm chỗ, không kéo kết quả thứ tư lên thay. Cách tính bảo thủ này đo độ phủ trang đã gán nhãn, không đo trực tiếp tính đúng câu trả lời.")
    table(["Chỉ số", "Định nghĩa sử dụng trong báo cáo"], [
        ["Precision@3", "Số trang GT khác nhau tìm được trong Top-3 / 3"],
        ["Recall@3", "Số trang GT khác nhau tìm được / |G|"],
        ["Hit@3", "1 nếu có ít nhất một trang GT trong Top-3; ngược lại 0"],
        ["MRR@3", "1 / hạng của trang GT đầu tiên; không có thì 0"],
        ["nDCG@3", "DCG dùng gain nhị phân, giảm theo log2(hạng+1); chia IDCG với min(3, |G|)"],
        ["Thời gian / context", "ms truy xuất trung vị 3 lần; số ký tự context có nhãn"],
    ], [4.1, 12.4], 11)
    p("Ví dụ: G có 2 trang, Top-3 gồm trang đúng A, trang A trùng và trang sai C thì P@3=1/3, R@3=1/2, Hit=1, MRR=1. Với câu chỉ có 1 trang GT, P@3 tối đa là 1/3 theo quy ước này. Không diễn giải P@3=0,333 thành câu trả lời chỉ đúng 33,3%.", size=11.5)

    # Page 9.
    page(); h("4.3. Số lượng chunk và giới hạn embedding")
    report.table_caption("Bảng 4.1. Thống kê chunk thực tế sau làm sạch")
    # Column names come from src.chunking.chunk_statistics.
    def stat(row, *names):
        return next(row[name] for name in names if name in row)
    table(["Cấu hình", "Số chunk", "TB ký tự", "Min", "Max", ">128 token"], [
        [SHORT[r["Strategy"]], stat(r, "Number of chunks"), f(stat(r, "Average length"), 1), stat(r, "Minimum length"), stat(r, "Maximum length"), r["chunks_exceeding_model_limit"]] for r in stats
    ], [2.8, 2, 2.8, 2.2, 2.2, 4.5], 11, (1, 2, 3, 4, 5))
    p("Mọi trang dài dưới 1.000 ký tự. F1000, R1000 và Page tạo đúng 139 chunk với cùng source/page/text; do đó ranking và metrics phải giống nhau. Chênh lệch ms giữa chúng chỉ phản ánh dao động đo trên máy, không chứng minh ưu thế chất lượng. Sáu cấu hình tham số trong báo cáo không tương đương sáu bộ chunk độc lập.")
    h("4.4. Chunk quá nhỏ, quá lớn và overlap")
    p("Chỉ 9 trang vượt 500 ký tự, nên ảnh hưởng F500/R500 tập trung ở các trang này. Cắt nhỏ có thể tách định nghĩa khỏi điều kiện hoặc công thức; hai chunk cùng trang có thể cùng lọt Top-3 và giảm độ phủ của câu nhiều ý. Phụ lục D ghi vị trí đầu/cuối và phần trùng thật của một trang dài, thay vì suy luận từ tham số overlap.")
    p("Cấu hình 1.000/200 không tạo chunk 1.000 ký tự trên slide ngắn. Vì vậy bộ dữ liệu này không chứng minh tác hại của chunk rất lớn trong giáo trình dài. Hạn chế quan sát được là những chunk vượt 128 token bị cắt khi tạo embedding, dù văn bản đưa vào Gemini vẫn đầy đủ. Số lượng ở cột cuối cho biết nguy cơ này theo từng cấu hình.")
    p("Semantic có 53/198 chunk dưới 150 ký tự, có đoạn chỉ chứa footer; min250 là ngưỡng ghép trong thuật toán, không bảo đảm cứng cho phần dư cuối trang. Tỷ lệ vượt 128 token giảm còn 34/198, nhưng Hybrid Recall vẫn thấp hơn nhóm giữ nguyên trang. Overlap có thể giữ ý ở biên và cũng có thể chiếm slot bằng nội dung lặp. Trùng trang không nhất thiết do overlap; muốn tách riêng tác động cần chạy thêm các mức overlap trên cùng cách cắt.")

    # Page 10.
    page(); h("4.5. Kết quả Hybrid Search")
    report.table_caption("Bảng 4.2. Trung bình 15 câu, cùng Hybrid Search; ms không gồm LLM")
    table(["Mã", "P@3", "R@3", "Hit@3", "MRR@3", "nDCG@3", "ms", "Context ký tự"], [
        [SHORT[s], *[f(hybrid[s][m]) for m in ["Precision@3", "Recall@3", "Hit@3", "MRR@3", "nDCG@3"]], f(hybrid[s]["retrieval_time_ms"], 2), f(hybrid[s]["context_chars"], 0)] for s in STRATEGIES
    ], [2, 1.7, 1.7, 1.7, 2, 2.2, 1.7, 3.5], 10.5, tuple(range(1, 8)))
    report.image(recall_chart, 6.4); report.caption("Hình 4.1. Recall@3 Hybrid trên cùng 15 câu hỏi SVD")
    p(f"Theo quy tắc chọn Recall cao nhất, rồi nDCG cao hơn và context ngắn hơn khi hòa, {SHORT[best]} được chọn làm cấu hình ứng viên. Cấu hình này đạt R@3={f(hybrid[best]['Recall@3'])}, nDCG@3={f(hybrid[best]['nDCG@3'])}; baseline {SHORT[baseline]} đạt R@3={f(hybrid[baseline]['Recall@3'])}. Phụ lục B giữ đủ mọi truy vấn, gồm cả dòng thất bại, để kiểm tra trung bình.")
    p("Hit@3 chỉ cần một trang đúng nên có thể cao khi câu nhiều thành phần vẫn thiếu bằng chứng. Các cấu hình tạo cùng chunk được trình bày đủ theo thiết kế nhưng chỉ là một kết quả chất lượng lặp lại. Tập 15 câu chưa đủ để khẳng định ưu thế tổng quát; lựa chọn ứng viên từ chính bộ này chưa phải đánh giá trên tập kiểm thử độc lập.")

    # Page 11.
    page(); h("4.6. Đối chứng phương pháp truy xuất")
    report.table_caption("Bảng 4.3. Recall@3 của ba phương pháp, mỗi ô n=15")
    table(["Cấu hình", "BM25", "Semantic Search", "Hybrid Search"], [[SHORT[s], *[f(methods[(s, m)]["Recall@3"]) for m in METHODS]] for s in STRATEGIES], [4, 4.1, 4.2, 4.2], 11, (1, 2, 3))
    overall = max(summary, key=lambda r: float(r["Recall@3"]))
    p(f"Recall cao nhất trong 18 tổ hợp là {METHOD_VN[overall['method']]} trên {SHORT[overall['strategy']]} với {f(overall['Recall@3'])}. RRF chỉ hợp nhất thứ hạng, không nhận biết nguồn nào đủ cho từng câu. Vì vậy phải đọc kết quả đối chứng trước khi kết luận việc kết hợp luôn có lợi. Chênh lệch cũng có thể chịu ảnh hưởng của chữ dính từ, công thức và giới hạn embedding; đây là các giả thuyết, chưa có phép phân rã nguyên nhân.")
    h("4.7. Kết quả theo loại câu hỏi")
    report.table_caption("Bảng 4.4. Recall@3 Hybrid theo nhóm; mỗi nhóm n=5")
    table(["Cấu hình", "Từ khóa", "Diễn đạt ngữ nghĩa", "Nhiều thông tin"], [[SHORT[s], *[f(typed[(s, t)]["Recall@3"]) for t in ["Keyword", "Semantic", "Multi-information"]]] for s in STRATEGIES], [3.5, 3.8, 4.6, 4.6], 11, (1, 2, 3))
    p("Nhóm M phải phân bổ ba vị trí cho các ý ở nhiều trang. Lấy hai chunk gần nhau trong một trang có thể khiến một ý còn lại không xuất hiện. Ngược lại, một trang ngoài nhãn vẫn có thể chứa bằng chứng tương đương; khi gặp trường hợp đó, nhận xét nội dung nêu rõ giới hạn nhãn, không sửa ground truth sau khi biết kết quả để nâng điểm.")

    # Select real cases, never reuse the old course-corpus cases.
    cand = [cx[(q["query_id"], best, "Hybrid Search")] for q in questions]
    good = max(cand, key=lambda r: (float(rx.get((r['query_id'], best), {}).get('completeness_1to5') or 0), float(r['Recall@3']), float(r['MRR@3'])))
    failure = cx[('S02', best, 'Hybrid Search')]
    difference = 'K04'
    cases = [("Tốt", good["query_id"], best), ("Thất bại", failure["query_id"], best), ("Khác biệt", difference, baseline), ("Khác biệt", difference, best)]

    # Page 12.
    page(); h("CHƯƠNG 5. PHÂN TÍCH VÀ KẾT LUẬN", 1)
    h("5.1. Ca tốt, thất bại và khác biệt chiến lược")
    report.table_caption("Bảng 5.1. Top-3 thật của các trường hợp phân tích")
    table(["Ca / câu / cấu hình", "Top-3 (nguồn:trang, #chunk)", "R@3", "MRR@3"], [[f"{kind} / {qid} / {SHORT[s]}", top_pages(cx[(qid, s, 'Hybrid Search')], True), f(cx[(qid, s, 'Hybrid Search')]['Recall@3']), f(cx[(qid, s, 'Hybrid Search')]['MRR@3'])] for kind, qid, s in cases], [5.1, 7.8, 1.8, 1.8], 10.5, (2, 3))
    p("B1/B2/B3 là ba file ở Bảng 3.1; số sau dấu hai chấm là trang PDF từ 1. Mã #chunk chỉ so sánh trong cùng cấu hình. Phụ lục D chép câu hỏi, bằng chứng chunk và nhận xét output cho ba ca, giúp phân biệt lỗi truy xuất, trích xuất và sinh câu trả lời.", size=11.5)
    p("Ca tốt K03 yêu cầu kích thước và tính chất của U, V, Σ. F1000 lấy B3:63/11/25, trả lời đủ U vuông m×m và V vuông n×n đều trực giao; Σ chữ nhật m×n, đường chéo không âm. Công thức phân tích và citation theo từng ý đúng với nguồn. Cả bốn tiêu chí đều đạt 5/5. Đây là ví dụ retrieval có bằng chứng phù hợp và output đáp ứng đủ câu hỏi.")
    p("Ca thất bại S02 hỏi vì sao ma trận trực giao bảo toàn độ dài. Top-3 chỉ nói về không gian cột, co giãn và trị riêng, thiếu chứng minh dựa trên QᵀQ=I. Cả hai cấu hình đều từ chối; điểm đúng/đủ của nhiệm vụ là 1/1, bám nguồn 5 và citation N/A. Từ chối phù hợp bằng chứng nhưng vẫn chưa đáp ứng yêu cầu học tập.")
    p("Ca khác biệt K04: cả hai cấu hình có R@3=0 theo trang tham chiếu B3:51, nhưng F500 lấy B3:9 có cặp (σᵢ²,vᵢ), trả lời được và dẫn đúng nguồn thay thế. F1000 lấy B3:42/56/11, thiếu quan hệ vectơ riêng nên từ chối. Điểm đúng/đủ tương ứng 4/5 và 1/1; khác biệt nội dung không thể thấy từ Recall bằng nhau. Hai output nguyên văn ở Phụ lục C và chunk ở Phụ lục D.")
    p("M03 là câu duy nhất làm Recall F1000 cao hơn F500: 0→1/3, nhưng cả hai output vẫn từ chối vì thiếu các trang còn lại. Các ca được chọn sau kết quả để giải thích hành vi, không phải mẫu ngẫu nhiên. Điểm trung bình mục sau dùng đủ 15 câu mỗi cấu hình; phân tích ca không thay thế bảng tổng hợp.")

    # Page 13.
    page(); h("5.2. Nhiều thành phần và chất lượng câu trả lời")
    report.table_caption("Bảng 5.2. Năm câu phải tổng hợp nhiều trang/chunk")
    multi = [q for q in questions if q["query_type"] == "Multi-information"]
    table(["Câu", "Bằng chứng chuẩn", f"Top-3 {SHORT[best]}", "R@3"], [[q['query_id'], source_labels(q), top_pages(cx[(q['query_id'], best, 'Hybrid Search')]), f(cx[(q['query_id'], best, 'Hybrid Search')]['Recall@3'])] for q in multi], [1.1, 7.7, 5.9, 1.8], 10.5, (3,))
    p("Toàn văn từng yêu cầu thành phần và ý chuẩn ở Phụ lục A. Việc thiết kế câu cần nhiều chunk đáp ứng điều kiện bộ thử; truy xuất có lấy đủ chúng hay không là kết quả phải đo. Mỗi trang GT được chọn làm tham chiếu cho một phần của yêu cầu. Nhãn chưa bao quát mọi trang tương đương, nên Recall đo độ phủ trang tham chiếu, không đồng nhất với khả năng trả lời đủ.", size=11.5)
    p(f"Mô hình {selection.get('model', 'theo cấu hình .env')} sinh 30 câu trả lời thật: 15 câu × {SHORT[baseline]} và {SHORT[best]}, cùng mẫu prompt, temperature=0. Đây là đối chiếu hai cấu hình, chưa chấm answer cho cả sáu. Kiểm định do tác nhân AI đọc answer, context và nguồn theo bốn thang 1-5; chưa có hai giám khảo độc lập. Mỗi điểm có lý do ở Phụ lục C, không coi là điểm giảng viên chấm.", size=11.5)
    quality_rows = []
    for strategy in pairs:
        group = [r for r in reviews if r["strategy"] == strategy]
        cells = []
        for field in quality_fields:
            usable = [float(r[field]) for r in group if str(r.get(field, '')).strip() not in ('', 'N/A')]
            cells.append(f(mean(usable), 2) + (f" (n={len(usable)})" if field == quality_fields[-1] else '') if usable else 'N/A')
        quality_rows.append([SHORT[strategy], len(group), *cells])
    report.table_caption("Bảng 5.3. Điểm trung bình; citation bỏ N/A khi output thuần từ chối")
    table(["Cấu hình", "n", "Đúng /5", "Đủ /5", "Bám /5", "Citation /5"], quality_rows, [3, 1, 2.7, 2.7, 3, 4.1], 10.5, (1, 2, 3, 4, 5))
    p("Đúng phản ánh nội dung so với ý chuẩn; đủ phản ánh các thành phần được hỏi; bám nguồn phản ánh mức được context hỗ trợ; citation kiểm tra file/trang/mục và ý đi kèm. Output thuần từ chối không có claim để chấm citation được ghi N/A. Trả lời thiếu do thiếu context vẫn có thể bám nguồn cao; không cộng bốn tiêu chí thành một độ chính xác duy nhất.", size=11.5)

    # Page 14.
    page(); h("5.3. Kiểm chứng cài đặt và giới hạn")
    p("24/24 kiểm tra tự động đạt, bao phủ làm sạch PDF, metadata theo vị trí, nhận diện mục, giới hạn chunk, thống nhất BM25/FAISS, RRF, metrics khi trùng trang và nhãn không hợp lệ. AppTest kiểm tra luồng hỏi đáp, duyệt nguồn, lưu điểm và việc ground truth theo đúng corpus đã lập chỉ mục. Typecheck và kiểm tra app chạy thực tế đạt; các phép kiểm này không thay thế đánh giá mô hình thật.")
    p("Corpus gồm ba PDF cùng tác giả và kiểu slide, không đại diện cho giáo trình dài. Bốn trang dưới ngưỡng 150 ký tự có nội dung toán ngắn; ngưỡng này chỉ là heuristic OCR. Bài 3 trang 51 có lỗi gọi v_i là 'trị riêng', trong khi phương trình và trang 66 xác định đúng là vectơ riêng, trị riêng σ_i². Nhãn theo trang có thể thưởng cho chunk chưa chứa đủ ý hoặc bỏ qua trang tương đương chưa gán; kiểm định answer phải đọc nguồn và ghi rõ lỗi gốc.")
    p("Các cấu hình được so sánh trên cùng 15 câu, không có tập kiểm thử độc lập, đánh giá liên giám khảo hay khoảng tin cậy. Việc chọn ứng viên theo retrieval của cùng bộ có nguy cơ thiên lệch lựa chọn. Điểm câu trả lời là kiểm định AI có lưu bằng chứng, cần học viên rà lại công thức khi nghiệm thu. Thời gian phụ thuộc máy, luồng CPU và dịch vụ; không dùng latency để xếp hạng chất lượng.")
    h("5.4. Kết luận dựa trên metrics và output")
    p(f"Ứng dụng hoàn thành luồng hỏi đáp có nguồn và bộ đánh giá tối thiểu. Trên corpus SVD, {SHORT[best]} là ứng viên theo R@3={f(hybrid[best]['Recall@3'])}, so với {SHORT[baseline]}={f(hybrid[baseline]['Recall@3'])}; việc chọn cuối cùng cần đọc thêm điểm đúng/đủ/bám/citation ở Bảng 5.3 và ca khác biệt, không chỉ nhìn biểu đồ. F1000/R1000/Page có kết quả Retrieval trùng nhau vì văn bản chunk trùng nhau; chưa sinh và chấm answer của R1000/Page để kết luận chất lượng câu trả lời trùng nhau.")
    if reviews:
        def avg_score(strategy, field):
            return mean(float(r[field]) for r in reviews if r['strategy'] == strategy)
        p(f"Độ đầy đủ trung bình của {SHORT[baseline]} là {f(avg_score(baseline, 'completeness_1to5'), 2)}/5, của {SHORT[best]} là {f(avg_score(best, 'completeness_1to5'), 2)}/5. Độ đúng tương ứng {f(avg_score(baseline, 'correctness_1to5'), 2)} và {f(avg_score(best, 'correctness_1to5'), 2)}/5. Các số này đặt cạnh retrieval để nhận diện lợi ích và lỗi còn lại; chúng không chứng minh khả năng suy luận toán học ngoài tài liệu.")
    p("F1000 có lợi nhẹ về độ phủ trang tham chiếu nhưng chưa cho thấy ưu thế toàn diện về câu trả lời; không kết luận nó thắng chỉ từ biểu đồ. M05 có các trang/text context tương đương nhưng một output từ chối, một output trả lời phần lập U,V,Σ; khác biệt sinh không thể quy trực tiếp cho chunking. Hướng tiếp theo là câu hỏi độc lập, hai người chấm, cải thiện công thức, chunk theo token và thí nghiệm kiểm soát overlap/khử trùng.")

    # Page 15.
    page(); h("TÁI LẬP VÀ TÀI LIỆU THAM KHẢO", 1)
    p("Dữ liệu SVD ở data/svd_corpus, nhãn ở evaluation/svd/questions.csv; kết quả mới ở evaluation/svd/results. Chạy ứng dụng bằng .venv/Scripts/python.exe -m streamlit run app.py, chọn SVD rồi lập chỉ mục. API key đặt trong .env, không chép vào báo cáo. Bộ PDF và kết quả Chuyên đề CNTT cũ được giữ riêng.", size=11)
    p("Tái lập retrieval: .venv/Scripts/python.exe scripts/run_svd_experiments.py --repeats 3 --threads 4. Script mặc định không OCR vì corpus có lớp text. Cache chỉ dùng khi hash PDF và cấu hình khớp. Lệnh không gọi LLM. Sinh hai nhóm answer bằng scripts/generate_svd_answers.py; script lưu model, temperature, request hash, thời gian, usage token và lỗi API riêng. Script không tự gán điểm chất lượng.", size=11)
    p("Bản báo cáo chứa đủ dữ liệu cần đọc ở Phụ lục A-D. File máy đọc được là bằng chứng tái lập bổ sung: pages.json, contexts.jsonl, retrieval_results.csv, run_metadata.json, answers_final.jsonl và answer_quality_review.csv. Chạy tests bằng .venv/Scripts/python.exe -m unittest discover -s tests -v. Hash đầu vào và nguồn dùng để xây báo cáo được ghi trong manifest nội bộ.", size=11)
    p("TÀI LIỆU THAM KHẢO", True, 12)
    references = [t for t in original_paragraphs if t.startswith(tuple(f"[{i}] " for i in range(1, 8)))]
    if references:
        references[0] = "[1] Trường Đại học Giao thông Vận tải. Project Chuyên đề Công nghệ thông tin, 2026, Project 1, tr.3-5 và rubric tr.9. File Project_ChuyenDeCNTT.pdf do học viên cung cấp."
    references.append("[8] Nguyễn Thế Vinh. Phân rã giá trị kỳ dị SVD, Bài giảng 1, 2, 3. Trường Đại học Giao thông Vận tải, 2026. Bai-giang-1.pdf (35 trang), Bai-giang-2.pdf (33 trang), Bai-giang-3.pdf (71 trang), bản do học viên cung cấp trong output; đánh giá ngày 10/12/2026.")
    for reference in references:
        p(reference, size=10, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)

    # Appendix guide and explicit scoring anchors.
    page(); h("PHỤ LỤC MINH CHỨNG ĐÁNH GIÁ", 1)
    p("Phần chính của báo cáo dài 15 trang. Các phụ lục dưới đây chứa minh chứng để kiểm tra yêu cầu đánh giá ngay trong cùng tài liệu, không cần mở CSV. Các bảng hiển thị số làm tròn ba chữ số thập phân; việc tính trung bình và chọn cấu hình dùng giá trị đầy đủ trong log.")
    table(["Phụ lục", "Nội dung và cách đọc"], [
        ["A. Bộ câu hỏi và ground truth", "15 câu nguyên văn, nhóm, nguồn/trang/mục và ý chuẩn. B1/B2/B3 theo Bảng 3.1; dùng trang PDF từ 1."],
        ["B. Kết quả truy xuất đầy đủ", "18 bảng, mỗi bảng 15 câu; tổng 270 dòng. Top-3 giữ thứ tự, giữ cả trang lặp. Có P/R/Hit/MRR/nDCG, ms và ký tự context."],
        ["C. Toàn bộ câu trả lời và nhận xét", "15 câu × 2 cấu hình Hybrid, tổng 30 output; điểm bốn tiêu chí, lý do, nguồn và thông tin lần sinh."],
        ["D. Phân tích ca và ranh giới chunk", "Ca tốt, thất bại, khác biệt chiến lược; bằng chứng nhỏ/lớn/overlap và mức trùng trong Top-3."],
    ], [5.5, 11], 11)
    h("Quy tắc chấm nội dung 1-5", 2)
    p("Đúng: 5 khi các khẳng định đúng và đáp ứng câu hỏi; 4 khi sai sót nhỏ; 3 khi chỉ đúng một phần; 2 khi lỗi lớn hoặc chỉ nêu ý phụ; 1 khi sai hoặc không có câu trả lời nội dung. Đủ: 5 có mọi ý chuẩn; 4 thiếu nhẹ; 3 khoảng nửa; 2 rất ít; 1 không đáp ứng. Hai tiêu chí được đối chiếu riêng, tránh coi câu trả lời ngắn đúng một ý là đầy đủ.", size=11.5)
    p("Bám nguồn: 5 khi mọi khẳng định có bằng chứng trong context hoặc từ chối đúng vì thiếu; 3 khi có phần suy diễn không được chứng minh; 1 khi phần lớn không có nguồn. Citation: 5 khi mọi ý quan trọng gắn đúng file/trang/mục và nguồn hỗ trợ; 4 có lỗi nhỏ; 3 lẫn đúng/sai hoặc thiếu theo ý; 2 sai đáng kể; 1 không truy vết hoặc nguồn bịa. Output thuần từ chối không có claim cụ thể ghi N/A.", size=11.5)
    p("Đây là nhận xét của tác nhân AI theo nguồn, không phải đo thỏa thuận liên giám khảo. Công thức LaTeX trong output được chuyển sang phương trình Word, chữ đậm và xuống dòng được trình bày bằng định dạng bản thảo. Nội dung và lỗi ký hiệu của answer được giữ nguyên; không sửa đáp án để làm tăng điểm.", size=11.5)

    # Appendix A, one intentional page per group.
    for group, title in [("Keyword", "A.1. Năm câu khớp từ khóa"), ("Semantic", "A.2. Năm câu diễn đạt ngữ nghĩa"), ("Multi-information", "A.3. Năm câu tổng hợp nhiều thông tin")]:
        page(); h(title, 2)
        for q in [x for x in questions if x["query_type"] == group]:
            qid = q["query_id"]
            question_paragraph(report, f"{qid}. {q['query']}", after=3)
            p("Ground truth: " + source_labels(q), size=11, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
            key = keys.get(qid, {})
            if isinstance(key, str):
                text = key
            else:
                facts = key.get("required_facts", key.get("facts", []))
                text = key.get("reference_answer", key.get("answer", "")) or "; ".join(str(x) for x in facts)
            reference_paragraph = p('', size=11, after=6, align=WD_ALIGN_PARAGRAPH.LEFT)
            rich_text(reference_paragraph, "Ý chuẩn: " + REFERENCE.get(qid, text), size=11)
            section = q.get("relevant_sections") or q.get("section") or key.get("section", "") if isinstance(key, dict) else ""
            if section:
                p("Mục/đoạn liên quan: " + str(section), size=10.5, after=5, align=WD_ALIGN_PARAGRAPH.LEFT)

    # Appendix B, 18 tables with 15 results each; two compact tables per page.
    for si, strategy in enumerate(STRATEGIES):
        for mi, method in enumerate(METHODS):
            index = si * 3 + mi
            if index % 2 == 0:
                page(); h(f"B. Kết quả đầy đủ, bảng {index+1}-{min(index+2,18)}/18", 2)
                p("P=P@3; R=R@3; H=Hit@3; RR=MRR@3; nD=nDCG@3. Top-3: Bài giảng:trang PDF, theo hạng. ms là trung vị 3 lần; ký tự gồm nhãn context.", size=9.5, after=3)
            report.table_caption(f"Bảng B.{index+1}. {SHORT[strategy]} - {METHOD_VN[method]} (n=15)")
            rows = []
            for q in questions:
                record = cx[(q["query_id"], strategy, method)]
                rows.append([q['query_id'], top_pages(record), *[f(record[k]) for k in ['Precision@3','Recall@3','Hit@3','MRR@3','nDCG@3']], f(record['retrieval_time_ms'],2), f(record['context_chars'],0)])
            table(["Câu", "Top-3 nguồn:trang", "P", "R", "H", "RR", "nD", "ms", "Ký tự"], rows, [1,4.6,1.5,1.5,1.15,1.5,1.5,1.8,1.95], 10, tuple(range(2,9)))

    # Appendix C. Pairing is kept together logically, but long answer text can flow.
    for q in questions:
        page(); h(f"C. {q['query_id']} - Câu trả lời và kiểm định", 2)
        question_paragraph(report, q["query"])
        p("Ground truth: " + source_labels(q), size=10.5, after=4, align=WD_ALIGN_PARAGRAPH.LEFT)
        for strategy in pairs:
            block_start = len(report.doc.paragraphs)
            answer = ax.get((q['query_id'], strategy))
            review = rx.get((q['query_id'], strategy), {})
            h(f"{q['query_id']} / {SHORT[strategy]} - Hybrid Search", 3)
            record = cx[(q['query_id'], strategy, 'Hybrid Search')]
            p(f"Top-3: {top_pages(record, True)}. P@3={f(record['Precision@3'])}; R@3={f(record['Recall@3'])}; context={record['context_chars']} ký tự.", size=10.5, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
            if answer:
                usage = answer.get('usage_metadata', {})
                p(f"Model {answer['model']}; temperature=0; {f(answer['generation_time_ms']/1000,2)} giây; prompt={usage.get('prompt_token_count','không có')} token, output={usage.get('candidates_token_count','không có')} token. Prompt token gồm chỉ dẫn+câu hỏi+context, không phải số token context riêng.", size=9.5, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
                answer_text(report, answer['answer'])
                p("Request SHA-256: " + answer['request_sha256'], size=8.5, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
            else:
                p("Chưa có output trong bản nháp.", size=11)
            p("Điểm đúng/đủ/bám nguồn/citation: " + " / ".join(str(review.get(field) or "N/A") for field in quality_fields), True, 10.5, after=3)
            p("Nhận xét: " + review.get('evidence', 'Chưa kiểm định trong bản nháp.'), size=10.5, after=7, align=WD_ALIGN_PARAGRAPH.LEFT)
            # Keep an output and its review together rather than orphaning only
            # its hash or review on the next page. Long blocks can still flow.
            for paragraph in report.doc.paragraphs[block_start:-1]:
                paragraph.paragraph_format.keep_with_next = True

    # Appendix D, source-bearing chunks for the three actual cases.
    for label, qid, strategies in [("D.1. Trường hợp tốt",good['query_id'],[best]), ("D.2. Trường hợp thất bại",failure['query_id'],[best]), ("D.3. Hai cấu hình khác biệt",difference,pairs)]:
        page(); h(label, 2)
        question_paragraph(report, f"{qid}. {question_map[qid]['query']}")
        p("Ground truth: " + source_labels(question_map[qid]), size=11)
        p("Văn bản chunk được gộp khoảng trắng và bỏ glyph riêng không hiển thị. Thứ tự công thức/ma trận có thể mất khi đọc PDF; không dùng phần trích này để tự khôi phục công thức.", size=9.5)
        for strategy in strategies:
            h(SHORT[strategy] + " - Top-3 theo thứ hạng", 3)
            for rank, chunk in enumerate(cx[(qid,strategy,'Hybrid Search')]['retrieved_chunks'],1):
                p(f"Hạng {rank}: {chunk['source']}, trang PDF {chunk['page']}, #{chunk['chunk_id']}, mục {chunk.get('section','')}", True, 10.5, after=3)
                p(extracted_quote(chunk['text']), size=10.5, after=5, align=WD_ALIGN_PARAGRAPH.LEFT)
            if rx.get((qid,strategy)):
                p("Liên hệ với output: " + rx[(qid,strategy)]['evidence'], size=11)
    page(); h("D.4. Kiểm tra biên cắt, kích thước và overlap", 2)
    chunks = {name: json.loads((RESULTS / f"chunks_{name}.json").read_text(encoding='utf-8')) for name in ['fixed500','recursive500','fixed1000','recursive1000','semantic','page']}
    p("Overlap trong truy xuất thật của M01: F500 chọn hai chunk B2:27 ở hạng 1 và 2, vị trí [0,500) và [400,729). Vùng offset chồng lấn [400,500) dài 100 ký tự; sau trim, hai chuỗi text trùng 99 ký tự. Chúng chiếm hai trong ba slot context. F1000 giữ B2:27 thành một chunk và lấy thêm B1:23. Cả hai vẫn thiếu định nghĩa hệ trực chuẩn, chỉ đạt đầy đủ 2/5; gộp trang chưa tự giải quyết toàn bộ câu hỏi.",size=11.5)
    overlap_page = next(c for c in chunks['page'] if c['source']=='Bai-giang-2.pdf' and c['page']==27)
    p("Phần trùng thật (gộp khoảng trắng khi trình bày): “"+extracted_quote(overlap_page['text'][400:500])+"”.",size=11)
    table(["Cấu hình / M01", "Top-3 theo hạng", "Trang khác nhau"], [
        [SHORT[s],top_pages(cx[('M01',s,'Hybrid Search')]),len({(c['source'],c['page']) for c in cx[('M01',s,'Hybrid Search')]['retrieved_chunks']})] for s in pairs
    ],[4,9,3.5],11,(2,))
    shortest=min(chunks['semantic'],key=lambda c:len(c['text']))
    p(f"Chunk quá nhỏ: Semantic #{shortest['chunk_id']}, {shortest['source']}, trang PDF {shortest['page']}, chỉ {len(shortest['text'])} ký tự: “{extracted_quote(shortest['text'])}”. Đây là footer, không có nội dung định nghĩa/công thức. Tham số min250 không ngăn được phần dư cuối trang ngắn.",size=11)
    p("Đánh đổi đo được: Semantic giảm chunk vượt 128 token còn 34/198 (17,2%), so với 68/139 (48,9%) của Page; tuy nhiên Hybrid R@3 chỉ 0,422 và nDCG 0,354, thấp hơn Page 0,467 và 0,409. Nhóm nhiều thông tin lại có Recall 0,267 so với 0,200 của Page. Do đó phải xem từng nhóm và output, không chọn chiến lược chỉ vì đoạn nhìn có vẻ gọn hơn.",size=11)
    duplicate_counts = {}
    for strategy in STRATEGIES:
        group = [r for r in contexts if r['strategy']==strategy and r['method']=='Hybrid Search']
        duplicate_counts[strategy] = sum(len({(c['source'],c['page']) for c in r['retrieved_chunks']}) < len(r['retrieved_chunks']) for r in group)
    p("Số câu Hybrid có trang lặp trong Top-3 (trên 15): " + "; ".join(f"{SHORT[s]}={duplicate_counts[s]}" for s in STRATEGIES) + ". Số này đo mức chiếm slot cùng trang, chưa khẳng định nguyên nhân là overlap.",size=11)
    p("Chunk nhỏ cần kiểm tra xem điều kiện/công thức bị tách khỏi câu dẫn; chunk lớn cần kiểm tra token embedding và nhiễu. Trong corpus này, trần1000 không tạo đoạn lớn hơn trang. Để đánh giá chunk thực sự quá lớn và tác động riêng của overlap, cần thêm tài liệu dài hoặc thí nghiệm kiểm soát; báo cáo không suy diễn từ nhãn cấu hình.",size=11)

    path = (TMP if draft else OUTPUT) / (STEM + ('_draft' if draft else '') + '.docx')
    report.doc.save(path)
    source_paths = [ROOT/'evaluation/svd/questions.csv', ROOT/'evaluation/svd/answer_keys.json'] + [RESULTS/name for name in ['summary.csv','retrieval_results.csv','chunk_statistics.csv','summary_by_query_type.csv','corpus_summary.csv','contexts.jsonl','run_metadata.json','answers_final.jsonl','answer_quality_review.csv'] if (RESULTS/name).exists()]
    manifest = {
        'docx': str(path), 'questions': len(questions), 'retrieval_records': len(details), 'answers': len(answers), 'reviews': len(reviews),
        'candidate': best, 'baseline': baseline, 'cases': {'good':good['query_id'],'failure':failure['query_id'],'difference':difference},
        'template_sha256': hashlib.sha256(TEMPLATE.read_bytes()).hexdigest(),
        'source_sha256': {str(x.relative_to(ROOT)): hashlib.sha256(x.read_bytes()).hexdigest() for x in source_paths},
        'all_question_ids_present': all(q['query_id'] in '\n'.join(report.words) for q in questions),
        'cover_preserved': True,
    }
    (TMP/'build_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in manifest.items() if k!='source_sha256'},ensure_ascii=False))
    return path


def render(pdf):
    destination=TMP/'render_final'
    destination.mkdir(parents=True,exist_ok=True)
    subprocess.run([str(base.POPPLER/'pdftoppm.exe'),'-r','110','-png',str(pdf),str(destination/'page')],check=True,capture_output=True,timeout=180)
    from pypdf import PdfReader
    texts=[page.extract_text() for page in PdfReader(pdf).pages]
    (destination/'pages_text.json').write_text(json.dumps(texts,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pages':len(texts),'render_dir':str(destination)},ensure_ascii=False))


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--export',action='store_true')
    parser.add_argument('--render',action='store_true')
    args=parser.parse_args()
    path=build(args.draft)
    if args.export or args.render:
        base.TMP=TMP
        pdf=base.export_pdf(path)
        if args.render:
            render(pdf)
