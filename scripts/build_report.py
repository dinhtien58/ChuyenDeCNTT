"""Build the source-backed Vietnamese Project 1 report with the bundled Python.

Use --draft for an internal draft before all 18 answer reviews are available.
Use --export to update the native TOC in hidden Microsoft Word and export PDF.
Use --render to render every exported page with the bundled Poppler.
The builder never calls an LLM and reads the final experiment artifacts as input.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
from collections import defaultdict
from statistics import mean

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, Line, String, Polygon
from reportlab.graphics import renderPDF
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.lib import colors

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'evaluation/results'
OUTPUT = ROOT / 'output/report'
ASSETS = OUTPUT / 'assets'
TMP = ROOT / 'tmp/report'
RUNTIME = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies'
POPPLER = RUNTIME / 'native/poppler/Library/bin'
FONT = Path('C:/Windows/Fonts')
STRATEGIES = ['Fixed-size (500/100)', 'Recursive (500/100)', 'Fixed-size (1000/200)',
              'Recursive (1000/200)', 'Semantic (80/250/900)', 'Page-based (1 trang/chunk)']
SHORT = dict(zip(STRATEGIES, ['F500', 'R500', 'F1000', 'R1000', 'Semantic', 'Page']))
SOURCE = {'Buoi2_SemanticSearch_Lab.pdf': 'B2-Lab', 'Buoi3_ChuyenDeCNTT.pdf': 'B3',
          'Buoi3_HybridSearch_Lab.pdf': 'B3-Lab', 'Buoi4_Chunking_HybridRAG_Code.pdf': 'B4-Code',
          'Buoi4_ChuyenDeCNTT.pdf': 'B4', 'Project_ChuyenDeCNTT.pdf': 'Đề'}


def read_csv(name):
    with (RESULTS / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def read_jsonl(name):
    path = RESULTS / name
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []


def fmt(value, digits=3):
    return f'{float(value):.{digits}f}'.replace('.', ',')


def add_field(paragraph, instruction, cached=''):
    run = paragraph.add_run()
    begin = OxmlElement('w:fldChar'); begin.set(qn('w:fldCharType'), 'begin')
    text = OxmlElement('w:instrText'); text.set(qn('xml:space'), 'preserve'); text.text = instruction
    separator = OxmlElement('w:fldChar'); separator.set(qn('w:fldCharType'), 'separate')
    cached_text = OxmlElement('w:t'); cached_text.text = cached
    end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end')
    for element in (begin, text, separator, cached_text, end): run._r.append(element)


def set_font(style, size=13, bold=False):
    style.font.name = 'Times New Roman'; style.font.size = Pt(size); style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None: rfonts = OxmlElement('w:rFonts'); rpr.insert(0, rfonts)
    for key in list(rfonts.attrib):
        if 'Theme' in key or 'theme' in key: del rfonts.attrib[key]
    for key in ('ascii', 'hAnsi', 'eastAsia', 'cs'): rfonts.set(qn('w:' + key), 'Times New Roman')


class Report:
    def __init__(self):
        self.doc = Document()
        self.words = []
        section = self.doc.sections[0]
        section.page_width = Cm(21); section.page_height = Cm(29.7)
        section.left_margin = Cm(2.5); section.right_margin = Cm(2)
        section.top_margin = Cm(2); section.bottom_margin = Cm(2)
        section.header_distance = Cm(0.8); section.footer_distance = Cm(0.8)
        section.different_first_page_header_footer = True
        for name in ('Normal', 'Body Text', 'Caption', 'Header', 'Footer', 'Title', 'Subtitle', 'TOC 1', 'TOC Heading'):
            try: set_font(self.doc.styles[name], 13 if name in ('Normal', 'Body Text') else 11)
            except KeyError: pass
        normal = self.doc.styles['Normal'].paragraph_format
        normal.space_after = Pt(5); normal.line_spacing = 1.08
        normal.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        normal.widow_control = True
        for name, size in [('Heading 1', 14), ('Heading 2', 13), ('Heading 3', 13)]:
            set_font(self.doc.styles[name], size, True)
            pf = self.doc.styles[name].paragraph_format
            pf.space_before = Pt(8); pf.space_after = Pt(5)
            pf.keep_with_next = True; pf.keep_together = True; pf.line_spacing = 1.05
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER if name == 'Heading 1' else WD_ALIGN_PARAGRAPH.LEFT
        for border in self.doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):
            border.set(qn('w:val'), 'nil')
        hp = section.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hp.add_run('CHUYÊN ĐỀ CNTT - PROJECT 1').font.size = Pt(9)
        fp = section.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_field(fp, 'PAGE', '1')
        update = OxmlElement('w:updateFields'); update.set(qn('w:val'), 'true')
        self.doc.settings.element.append(update)
        self.doc.core_properties.title = 'Project 1 - Trợ lý hỏi đáp tài liệu học tập sử dụng Hybrid Search và Chunking'
        self.doc.core_properties.subject = 'Báo cáo Chuyên đề Công nghệ thông tin, kết quả thực nghiệm 08/12/2026'
        self.doc.core_properties.author = ''

    def p(self, text='', bold=False, size=None, align=None, after=None):
        p = self.doc.add_paragraph()
        r = p.add_run(text); r.bold = bold
        if size: r.font.size = Pt(size)
        if align is not None: p.alignment = align
        if after is not None: p.paragraph_format.space_after = Pt(after)
        self.words.append(text)
        return p

    def h(self, text, level=2):
        self.words.append(text); return self.doc.add_heading(text, level)

    def page(self): self.doc.add_page_break()

    def caption(self, text):
        p = self.p(text, size=11, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.paragraph_format.keep_with_next = False

    def table_caption(self, text):
        p = self.p(text, size=11, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(2)

    def table(self, headers, rows, widths=None, size=11):
        table = self.doc.add_table(rows=1, cols=len(headers))
        table.autofit = False
        if widths:
            for col, width in zip(table.columns, widths): col.width = Cm(width)
        for cell, value in zip(table.rows[0].cells, headers): cell.text = str(value)
        repeat = OxmlElement('w:tblHeader'); repeat.set(qn('w:val'), 'true'); table.rows[0]._tr.get_or_add_trPr().append(repeat)
        for row in rows:
            for cell, value in zip(table.add_row().cells, row): cell.text = str(value)
        for ri, row in enumerate(table.rows):
            cant_split = OxmlElement('w:cantSplit'); row._tr.get_or_add_trPr().append(cant_split)
            for ci, cell in enumerate(row.cells):
                if widths: cell.width = Cm(widths[ci])
                tcpr = cell._tc.get_or_add_tcPr()
                borders = OxmlElement('w:tcBorders')
                for side in ('top', 'left', 'bottom', 'right'):
                    b = OxmlElement('w:' + side); b.set(qn('w:val'), 'single'); b.set(qn('w:sz'), '4'); b.set(qn('w:color'), 'B8B8B8'); borders.append(b)
                tcpr.append(borders)
                if ri == 0:
                    shade = OxmlElement('w:shd'); shade.set(qn('w:fill'), 'EEEEEE'); tcpr.append(shade)
                for p in cell.paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.line_spacing = 1.02; p.paragraph_format.space_after = Pt(3)
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.keep_with_next = ri == 0
                    for run in p.runs: run.font.size = Pt(size); run.bold = ri == 0
                self.words.append(cell.text)
        self.p('', size=2, after=0)
        return table

    def image(self, path, max_height=7.3):
        with Image.open(path) as im: ratio = im.height / im.width
        width = min(16.5, max_height / ratio)
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(3)
        p.add_run().add_picture(str(path), width=Cm(width))


def pdf_asset(drawing, stem):
    path = ASSETS / f'{stem}.pdf'
    renderPDF.drawToFile(drawing, str(path))
    prefix = ASSETS / stem
    subprocess.run([str(POPPLER / 'pdftoppm.exe'), '-r', '180', '-png', '-singlefile', str(path), str(prefix)], check=True, capture_output=True)
    return prefix.with_suffix('.png')


def make_assets(hybrid):
    pdfmetrics.registerFont(TTFont('TimesVN', str(FONT / 'times.ttf')))
    pdfmetrics.registerFont(TTFont('TimesVNBold', str(FONT / 'timesbd.ttf')))
    ink = colors.HexColor('#203D36'); gray = colors.HexColor('#EEF2EF')
    d = Drawing(600, 195)
    boxes = [(10, 133, 100, 'PDF theo trang'), (130, 133, 100, 'Làm sạch / OCR'),
             (250, 133, 100, 'Chunk + metadata'), (370, 133, 100, 'Embedding'),
             (490, 133, 100, 'BM25 + FAISS'), (490, 45, 100, 'RRF → Top-3'),
             (310, 45, 140, 'Context có nguồn'), (130, 45, 140, 'LLM + citation')]
    for x, y, w, label in boxes:
        d.add(Rect(x, y, w, 38, strokeColor=ink, fillColor=gray, rx=4, ry=4))
        d.add(String(x + w/2, y+15, label, textAnchor='middle', fontName='TimesVN', fontSize=11, fillColor=ink))
    def arrow(x1,y1,x2,y2):
        d.add(Line(x1,y1,x2,y2,strokeColor=ink,strokeWidth=1.2))
        if x2>x1: points=[x2,y2,x2-5,y2+3,x2-5,y2-3]
        elif x2<x1: points=[x2,y2,x2+5,y2+3,x2+5,y2-3]
        else: points=[x2,y2,x2-3,y2+5,x2+3,y2+5]
        d.add(Polygon(points,fillColor=ink,strokeColor=ink))
    for x in (110,230,350,470): arrow(x,152,x+20,152)
    arrow(540,133,540,83); arrow(490,64,450,64); arrow(310,64,270,64)
    d.add(String(300,12,'Câu hỏi được mã hóa bằng cùng mô hình; chỉ mục dùng cùng danh sách chunk.',textAnchor='middle',fontName='TimesVN',fontSize=10))
    pipeline = pdf_asset(d, 'pipeline')
    chart = Drawing(600, 210)
    bc = VerticalBarChart(); bc.x=45; bc.y=35; bc.height=145; bc.width=530
    bc.data=[[float(hybrid[s]['Recall@3']) for s in STRATEGIES]]
    bc.categoryAxis.categoryNames=[SHORT[s] for s in STRATEGIES]
    bc.categoryAxis.labels.fontName='TimesVN'; bc.categoryAxis.labels.fontSize=11
    bc.valueAxis.valueMin=0; bc.valueAxis.valueMax=1; bc.valueAxis.valueStep=0.2
    bc.valueAxis.labels.fontName='TimesVN'; bc.valueAxis.labels.fontSize=10
    bc.bars[0].fillColor=colors.HexColor('#34765E'); bc.bars[0].strokeColor=None
    bc.barLabels.fontName='TimesVN'; bc.barLabels.fontSize=10; bc.barLabelFormat='%.3f'
    chart.add(bc)
    chart.add(String(45,192,'Recall@3 của Hybrid Search trên cùng 15 câu hỏi',fontName='TimesVNBold',fontSize=12))
    return pipeline, pdf_asset(chart, 'hybrid_recall')


def context_for(contexts, strategy, query):
    return next(r for r in contexts if r['strategy']==strategy and r['query_id']==query and r['method']=='Hybrid Search')


def pages_text(record):
    return '; '.join(f"{SOURCE.get(c['source'],c['source'])} tr.{c['page']} (#{c['chunk_id']})" for c in record['retrieved_chunks'])


def create_report(draft=False):
    for directory in (OUTPUT, ASSETS, TMP): directory.mkdir(parents=True, exist_ok=True)
    summary = read_csv('summary.csv'); stats = read_csv('chunk_statistics.csv'); corpus = read_csv('corpus_summary.csv')
    meta = json.loads((RESULTS / 'run_metadata.json').read_text(encoding='utf-8'))
    contexts = read_jsonl('contexts.jsonl')
    hybrid = {r['strategy']:r for r in summary if r['method']=='Hybrid Search'}
    all_methods = {(r['strategy'],r['method']):r for r in summary}
    typed = {(r['strategy'],r['query_type']):r for r in read_csv('summary_by_query_type.csv') if r['method']=='Hybrid Search'}
    quality_path = RESULTS / 'answer_quality_review.csv'
    quality = read_csv('answer_quality_review.csv') if quality_path.exists() else []
    scored = [r for r in quality if all(str(r.get(c,'')).strip() for c in ['correctness_1to5','completeness_1to5','groundedness_1to5'])]
    pairs = {(r['strategy'],r['query_id']) for r in scored}
    if not draft and len(pairs)!=18: raise ValueError(f'Final report requires 18 reviewed pairs; found {len(pairs)}. Use --draft for an internal draft.')
    if not draft:
        final_answers = read_jsonl('answers_final.jsonl')
        if len(final_answers)!=18: raise ValueError('answers_final.jsonl must contain exactly 18 final successful outputs.')
        for review in scored:
            answer = next(a for a in final_answers if a['strategy']==review['strategy'] and a['query_id']==review['query_id'])
            if answer.get('error') or not answer.get('answer'): raise ValueError('Cannot include failed or empty API output in final report.')
            if hashlib.sha256(answer['answer'].encode('utf-8')).hexdigest()!=review['answer_sha256']:
                raise ValueError('Reviewed answer hash does not match the final output.')
    pipeline, recall_chart = make_assets(hybrid)
    report = Report(); p=report.p; h=report.h; table=report.table

    # 1: cover, following the prior thesis style; personal fields intentionally blank.
    center=WD_ALIGN_PARAGRAPH.CENTER
    p('TRƯỜNG ĐẠI HỌC GIAO THÔNG VẬN TẢI',True,14,center)
    p('KHOA CÔNG NGHỆ THÔNG TIN',True,13,center)
    p('BỘ MÔN KỸ THUẬT PHẦN MỀM VÀ HỆ THỐNG SỐ',True,12,center)
    p('',after=26)
    p('BÁO CÁO KẾT THÚC HỌC PHẦN',True,17,center,12)
    p('HỌC PHẦN: CHUYÊN ĐỀ CÔNG NGHỆ THÔNG TIN',True,13,center)
    p('PROJECT 1',True,16,center,16)
    p('XÂY DỰNG TRỢ LÝ HỎI ĐÁP\nTÀI LIỆU HỌC TẬP SỬ DỤNG HYBRID SEARCH\nVÀ ĐÁNH GIÁ CÁC CHIẾN LƯỢC CHUNKING',True,18,center,20)
    p('Ứng dụng LearnLens',False,14,center,24)
    table(['Thông tin','Nội dung'],[
        ['Học viên thực hiện','........................................................................'],
        ['Mã học viên','........................................................................'],
        ['Giảng viên hướng dẫn','........................................................................'],
        ['Lớp / Khóa','Cao học Công nghệ thông tin - Năm học 2026'],
    ],[5,11.5],12)
    p('',after=30)
    p('Hà Nội, tháng 12 năm 2026',False,13,center)

    # 2: abstract + a real Word TOC.
    report.page(); p('TÓM TẮT',True,14,center)
    p('Báo cáo trình bày ứng dụng hỏi đáp trên tài liệu học tập, kết hợp BM25 và tìm kiếm vector FAISS bằng Reciprocal Rank Fusion (RRF). Hệ thống đọc PDF theo trang, làm sạch và OCR khi cần, giữ metadata nguồn/mục/trang, sau đó chia đoạn, tạo embedding và cung cấp context cho Gemini sinh câu trả lời có trích dẫn. Sáu cấu hình chunking được so sánh trên cùng mô hình embedding và bộ 15 câu hỏi gồm từ khóa, diễn đạt ngữ nghĩa và tổng hợp nhiều thông tin.')
    p('Thực nghiệm sử dụng 6 PDF với 46 trang, trong đó 17 trang lấy văn bản bằng OCR; 39 trang đạt ít nhất 150 ký tự không khoảng trắng. Có 270 tổ hợp truy vấn được lưu kết quả, tương ứng 6 cấu hình, 3 phương pháp truy xuất và 15 câu. Trong nhóm Hybrid Search, Recursive 1000/200 đạt Recall@3 = '+fmt(hybrid[STRATEGIES[3]]['Recall@3'])+' và Precision@3 = '+fmt(hybrid[STRATEGIES[3]]['Precision@3'])+'. Tuy nhiên, BM25 trên Semantic Chunking đạt Recall@3 = '+fmt(all_methods[(STRATEGIES[4],'Keyword Search')]['Recall@3'])+', cao hơn cấu hình hybrid tốt nhất trong bộ thử này. Kết quả cho thấy phải kiểm tra cả cách chia đoạn lẫn phương pháp truy xuất; việc hợp nhất hai bộ tìm kiếm không tự bảo đảm cải thiện chất lượng.')
    p('Phân tích câu trả lời được thực hiện trên ba câu đại diện qua sáu cấu hình, tách biệt chất lượng nội dung với tính đúng nguồn. Hạn chế chính là OCR nhiễu, nhãn trang chưa bao quát mọi nguồn tương đương và nhiều chunk vượt giới hạn 128 token đầu vào của mô hình embedding. Các kết luận chỉ áp dụng cho corpus và tập câu hỏi đã kiểm tra.')
    p('MỤC LỤC',True,14,center)
    add_field(p(), 'TOC \\o "1-1" \\h \\z \\u', 'Mục lục tự động được cập nhật khi xuất PDF bằng Word.')
    p('Từ viết tắt: RAG - sinh tăng cường truy xuất; LLM - mô hình ngôn ngữ lớn; OCR - nhận dạng ký tự quang học; RRF - hợp nhất nghịch đảo thứ hạng; GT - nhãn tham chiếu; FAISS - thư viện tìm kiếm vector.',size=11)

    # 3: problem and acceptance.
    report.page(); h('CHƯƠNG 1. BÀI TOÁN VÀ MỤC TIÊU',1)
    h('1.1. Bối cảnh và phát biểu bài toán')
    p('Sinh viên thường cần tra một khái niệm, đối chiếu hai phương pháp hoặc tìm ví dụ trong nhiều bài giảng. Tìm theo từ khóa giúp định vị thuật ngữ nhưng có thể bỏ sót cách diễn đạt tương đương. Ngược lại, câu trả lời chỉ dựa vào tri thức sẵn có của mô hình ngôn ngữ khó bảo đảm phù hợp tài liệu học phần. Bài toán vì vậy yêu cầu đồng thời tìm đúng bằng chứng và giúp người học quay lại kiểm tra nguồn.')
    p('Đầu vào là tập PDF do người dùng cung cấp cùng câu hỏi tiếng Việt. Đầu ra gồm danh sách Top-K chunk, thông tin tài liệu/mục/trang, context và câu trả lời tiếng Việt có citation. Người dùng có thể hỏi định nghĩa, giải thích, tìm ví dụ, so sánh khái niệm hoặc duyệt trực tiếp tài liệu theo trang. Đề tài lựa chọn phương án Hybrid Search của đề cương, đồng thời giữ BM25 và Semantic Search làm đối chứng [1].')
    h('1.2. Mục tiêu và phạm vi')
    p('Mục tiêu thực hiện là xây dựng một ứng dụng chạy được, so sánh chiến lược chunking trong điều kiện cố định và giải thích kết quả bằng cả metrics lẫn nội dung trả lời. Dự án sử dụng mô hình được huấn luyện sẵn, không huấn luyện LLM từ đầu. Corpus hiện giới hạn ở tài liệu Chuyên đề CNTT; việc có giao diện upload không đồng nghĩa đã đánh giá hiệu quả trên mọi giáo trình hoặc mọi ngôn ngữ.')
    report.table_caption('Bảng 1.1. Đối chiếu yêu cầu và bằng chứng thực hiện')
    table(['Yêu cầu Project 1','Cách đáp ứng và bằng chứng'],[
        ['Ít nhất 2 PDF, khoảng 30 trang','6 PDF, 46 trang vật lý; 39 trang đủ ngưỡng ký tự; corpus_summary.csv.'],
        ['Đọc theo trang, làm sạch, metadata','pdf_loader.py, chunking.py; truy vết source/page/section/chunk_id.'],
        ['Ít nhất 2 cách chunking','6 cấu hình thuộc Fixed-size, Recursive, Semantic và Page-based.'],
        ['Top-K, câu trả lời có nguồn','Tab Hỏi đáp, trình duyệt tài liệu theo nguồn/trang; prompt bám context.'],
        ['15 câu, ba nhóm, P@3/R@3','questions.csv; retrieval_results.csv có 270 dòng; cùng nhãn GT.'],
        ['Ba ca và nhiều thành phần','K01, M05, M02; phân tích thêm M01/M02/M03 ở Chương 5.'],
    ],[5.3,11.2],11)
    p('Báo cáo phân biệt chức năng đã cài đặt, kiểm tra tự động và chất lượng thực nghiệm. Một thao tác giao diện chạy đúng chỉ xác nhận luồng xử lý; một trang GT được truy xuất cũng chưa xác nhận chunk chứa đủ ý hoặc LLM trích dẫn chính xác. Cách phân biệt này là cơ sở để tránh diễn giải kết quả vượt quá bằng chứng.')

    # 4: theoretical overview.
    report.page(); h('CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ PHƯƠNG PHÁP',1)
    h('2.1. Pipeline RAG và đơn vị truy xuất')
    p('RAG kết hợp khả năng sinh ngôn ngữ với thông tin lấy từ một kho dữ liệu bên ngoài. Công trình của Lewis và cộng sự đặt nền tảng cho việc kết hợp bộ nhớ tham số với truy xuất tài liệu [2]. Trong ứng dụng này, tài liệu được xử lý trước khi có câu hỏi; tại thời điểm hỏi, retriever chọn các chunk rồi đưa chúng vào prompt. Đây là triển khai ứng dụng theo nguyên lý RAG, không tái huấn luyện mô hình theo kiến trúc gốc của bài báo.')
    report.image(pipeline,6); report.caption('Hình 2.1. Luồng dữ liệu của ứng dụng Hybrid RAG')
    p('Trang PDF là đơn vị lưu vị trí nguồn; chunk là đơn vị embedding, index và đưa vào context. Với Fixed-size, Recursive và Semantic, một trang có thể sinh nhiều chunk nhưng chunk không nối qua ranh giới trang. Page-based là đối chứng riêng giữ nguyên một trang. Giữ hai khái niệm tách biệt giúp citation có địa chỉ ổn định trong khi vẫn thay đổi độ hạt truy xuất.')
    h('2.2. BM25, embedding và FAISS')
    p('BM25 xếp hạng theo mức phù hợp từ vựng, có điều chỉnh tần suất từ và độ dài văn bản. Mã sử dụng BM25Okapi với token hóa Unicode bằng biểu thức \\w+, chuyển chữ thường và giữ dấu tiếng Việt. Cách này đơn giản, không phải bộ tách từ tiếng Việt chuyên dụng; các từ nhiều âm tiết được xem như nhiều token. Vì vậy, kết quả BM25 phụ thuộc mạnh vào cách viết thuật ngữ trong câu hỏi và OCR.')
    p('SentenceTransformer chuyển văn bản thành vector để so sánh ngữ nghĩa [3]. Thực nghiệm dùng sentence-transformers/distiluse-base-multilingual-cased-v2 [6], vector 512 chiều, CPU và 4 luồng Torch. Query và chunk dùng cùng mô hình, được normalize trước khi tìm kiếm. FAISS IndexFlatIP duyệt chính xác theo inner product; khi cả hai vector có chuẩn 1, điểm này tương đương cosine [5]. Đây là tìm kiếm chính xác trên bộ vector, không phải cấu hình ANN. Giới hạn max_seq_length thực của mô hình là 128 token, cần xem xét riêng với kích thước chunk tính bằng ký tự.')

    # 5: chunking and fusion.
    report.page(); h('2.3. Các chiến lược chunking và tham số')
    report.table_caption('Bảng 2.1. Sáu cấu hình chunking được so sánh')
    table(['Mã','Cấu hình thực nghiệm','Nguyên tắc'],[
        ['F500','Fixed-size 500/100','500 ký tự, overlap 100, bước dịch 400.'],
        ['R500','Recursive 500/100','Ưu tiên đoạn, dòng, câu, từ, ký tự.'],
        ['F1000','Fixed-size 1000/200','1000 ký tự, overlap 200, bước dịch 800.'],
        ['R1000','Recursive 1000/200','Cùng thứ tự separator, giới hạn lớn hơn.'],
        ['Semantic','Percentile 80; min250; max900','Đổi chủ đề theo cosine distance giữa câu.'],
        ['Page','Một trang PDF / chunk','Không overlap, độ dài phụ thuộc trang.'],
    ],[2.1,5.5,8.9],11)
    p('Fixed-size lấy các cửa sổ ký tự liên tiếp. Overlap giữ lại một phần nội dung ở ranh giới nhưng làm tăng số chunk và có thể chiếm nhiều vị trí Top-K bằng các đoạn gần giống nhau. Recursive dùng cùng giới hạn ký tự, song cố gắng chia tại dấu phân cách tự nhiên. Giá trị overlap của splitter là mức cấu hình, không bảo đảm mọi cặp đoạn đều trùng chính xác số ký tự đó. Hai cấu hình 500/100 bám thực hành học phần; 1000/200 là thí nghiệm bổ sung để quan sát tác động của đoạn lớn [1].')
    p('Semantic tách văn bản thành câu, tạo embedding rồi tính distance = 1 - cosine giữa các câu liền kề. Ngưỡng thay đổi chủ đề là percentile thứ 80 của danh sách distance trên trang. Chỉ ngắt theo thay đổi chủ đề khi đoạn hiện tại đã đạt 250 ký tự; nếu ghép câu tiếp làm vượt 900 ký tự thì buộc ngắt. Một câu quá dài được chia tiếp; đoạn cuối có thể ngắn hơn 250 ký tự. Vì vậy, min_chars là điều kiện ngắt theo ngữ nghĩa, không phải cận dưới tuyệt đối của mọi chunk. Phương pháp này không dùng overlap cố định.')
    h('2.4. Hợp nhất thứ hạng và tạo câu trả lời')
    p('Hybrid Search lấy 8 ứng viên BM25 và 8 ứng viên FAISS trên cùng danh sách chunk. Với mỗi chunk d, điểm hợp nhất được tính RRF(d) = Σᵣ 1 / (60 + rankᵣ(d)); chỉ những bảng xếp hạng có d mới đóng góp điểm. RRF dùng thứ hạng thay vì cộng điểm BM25 với cosine vốn khác thang đo [4]. Hệ thống chọn 3 chunk đầu của danh sách hợp nhất làm baseline; Top-K giao diện có thể điều chỉnh nhưng thực nghiệm giữ K = 3.')
    p('Context chứa nội dung cùng source, page, section và chunk_id. Prompt yêu cầu LLM chỉ sử dụng context, báo thiếu thông tin khi chưa đủ, không tự tạo nguồn và gắn citation cho từng ý quan trọng. Ví dụ định dạng là [Nguồn: Buoi4_ChuyenDeCNTT.pdf, trang PDF 5, mục Fixed-size Chunking]. Quy tắc prompt giúp kiểm soát hành vi nhưng không bảo đảm loại hết lỗi suy diễn; vì vậy báo cáo tiếp tục chấm tính đúng, đầy đủ, bám nguồn và citation sau khi sinh câu trả lời.')

    # 6: data and metadata.
    report.page(); h('CHƯƠNG 3. DỮ LIỆU VÀ THIẾT KẾ ỨNG DỤNG',1)
    h('3.1. Nguồn tài liệu và chất lượng trích xuất')
    report.table_caption('Bảng 3.1. Corpus PDF và số trang dùng OCR')
    table(['Ký hiệu / tài liệu PDF','Trang','OCR','Vai trò'],[
        [SOURCE[r['source']]+' / '+r['source'],r['pdf_pages'],r['ocr_pages'],
         'Đề cương yêu cầu' if r['source'].startswith('Project') else ('Mã thực hành xuất từ notebook' if ('Lab' in r['source'] or 'Code' in r['source']) else 'Bài giảng học phần')]
        for r in corpus
    ],[8.0,1.4,1.4,5.7],10.5)
    p('Tài liệu do người dùng cung cấp để phục vụ học tập. Các bản Lab/Code là PDF xuất từ notebook, không phải các nguồn kiến thức độc lập hoàn toàn với bài giảng. Corpus có cả đề cương Project nên những câu hỏi về yêu cầu đánh giá có thể tìm trực tiếp trong đề. Chưa có dữ kiện xác nhận quyền phân phối công khai toàn bộ tài liệu; phạm vi sử dụng hiện tại là nội bộ học tập và kiểm chứng dự án.')
    p('Tổng cộng 46/46 trang có văn bản sau trích xuất; 17 trang dùng OCR. Tuy nhiên, có 7 trang dưới ngưỡng 150 ký tự không khoảng trắng, gồm bìa, trang ít nội dung hoặc trang khó đọc. Do đó 39 trang đạt ngưỡng đủ chữ là bằng chứng bảo thủ hơn tổng trang vật lý; không đồng nhất ngưỡng kỹ thuật này với một phép chấm chất lượng nội dung. OCR được chạy bằng Tesseract 5.5.3 [7], vie+eng, zoom 2 và psm 6. Các sơ đồ, công thức và bố cục nhiều cột vẫn có thể bị nhận sai.')
    h('3.2. Làm sạch và tổ chức metadata')
    p('Bộ nạp ưu tiên text layer và chỉ thử OCR khi trang có ít ký tự. Sau đó mã loại ký tự rỗng, chuẩn hóa xuống dòng, thu gọn khoảng trắng/dòng trống và nối từ bị ngắt bởi dấu gạch nối cuối dòng. Các thao tác giữ nội dung trong từng trang, không nối toàn tài liệu thành một chuỗi. Văn bản OCR gốc được lưu để truy vết; sửa nhận diện tiêu đề không làm thay đổi nội dung dùng truy xuất.')
    p('Mỗi chunk lưu chunk_id, text, source, page, section, strategy và extraction_method; có thể kèm document_title, course, author/year và vị trí ký tự. Tác giả chưa biết được giữ null, không tự suy tên từ tài liệu khác. page là số thứ tự PDF từ 1, khác số trang in trong nội dung. Section được nhận diện theo heading; với OCR cần kiểm tra lại bằng trang gốc. BM25 và FAISS cùng tham chiếu vị trí của một danh sách chunk nên RRF hợp nhất đúng nội dung trong từng cấu hình.')

    # 7: implementation and actual UI.
    report.page(); h('3.3. Cấu trúc phần mềm và giao diện')
    p('Ứng dụng được tổ chức thành các module: pdf_loader.py đọc trang và OCR; chunking.py tạo các chiến lược; retrieval.py xây BM25/FAISS, RRF và context; rag.py dựng prompt và gọi Gemini; evaluation.py kiểm tra tập câu hỏi và tính metrics. app.py điều phối giao diện Streamlit. Cấu trúc này cho phép kiểm tra thuật toán độc lập với thao tác giao diện và chạy lại đánh giá từ script.')
    screenshot = ASSETS / 'ui_qa.png'
    caption = 'Hình 3.1. Phiên minh họa hỏi đáp M02; ảnh giao diện độc lập với lượt chấm CLI'
    if not screenshot.exists():
        screenshot = ASSETS / 'ui_welcome.png'; caption = 'Hình 3.1. Giao diện khởi đầu ứng dụng LearnLens'
    if screenshot.exists():
        report.image(screenshot,7.3); report.caption(caption)
    else:
        p('Bản nháp nội bộ: ảnh giao diện thực sẽ được bổ sung trước khi phát hành.',size=11)
    p('Người dùng chọn corpus mẫu hoặc tải PDF, bật OCR nếu cần, chọn ít nhất hai phương án chia đoạn rồi chuẩn bị chỉ mục. Tab Hỏi đáp cho phép nhập câu, chọn phương pháp và Top-K; từng kết quả hiển thị đoạn văn, nguồn, mục, trang và mã chunk. Tab so sánh chạy cùng câu hỏi trên các chỉ mục đã xây. Tab đánh giá dùng bộ mẫu hoặc CSV riêng, hiển thị metrics và cho tải dữ liệu. Chức năng duyệt tài liệu theo nguồn/trang giúp kiểm tra citation và tìm nội dung không cần suy diễn từ LLM.')
    h('3.4. Những điều chỉnh để làm rõ yêu cầu nghiệm thu')
    p('Các sửa đổi tập trung vào tính kiểm chứng: giữ đúng mục cho phần văn bản tiếp nối trước một heading; gắn section của Semantic Chunking theo vị trí thực; nhận Tesseract portable; cảnh báo corpus ít trang đủ chữ; bổ sung metadata tài liệu và trình duyệt trang nguồn. Khóa trạng thái của ô xem văn bản được gắn với nguồn/trang để tránh hiện nội dung cũ khi chuyển trang. Bộ đánh giá kiểm tra CSV thiếu cột, nhãn không hợp lệ và trang GT không tồn tại trước khi chạy.')
    p('API key được đọc từ môi trường hoặc ô nhập, không ghi vào mã nguồn. Kết quả hỏi đáp được giữ qua lần chạy lại giao diện và xóa khi corpus mới được nạp thành công. Các bài kiểm tra tự động dùng embedding giả để xác minh logic, còn bảng kết quả ở Chương 4 dùng mô hình thật; hai nhóm bằng chứng có mục đích khác nhau. Giao diện chạy local, chưa được dùng để khẳng định khả năng phục vụ đồng thời nhiều người dùng.')

    # 8: experiment design and metric definition.
    report.page(); h('CHƯƠNG 4. THỰC NGHIỆM VÀ KẾT QUẢ',1)
    h('4.1. Tập câu hỏi và điều kiện so sánh')
    p('Bộ đánh giá gồm 15 câu: K01-K05 khớp từ khóa; S01-S05 diễn đạt lại ngữ nghĩa; M01-M05 cần tổng hợp nhiều thành phần. Mỗi câu có query_id, query_type, query và mảng ground_truth_pages gồm source/page/section. Trước chạy, nhãn được đối chiếu trang PDF gốc: K01 bổ sung chunk_size 500; K03 thêm trang code chứa percentile; K05 sửa trang giá trị rrf_k = 60; M05 sửa trang code Precision/Recall. Dấu vết được lưu tại evaluation/GROUND_TRUTH_REVIEW.md.')
    p('Đây là bộ nhãn trang tham chiếu đã chọn, chưa phải chú giải toàn bộ các trang liên quan trong corpus. Cùng nội dung có thể xuất hiện ở slide, code và đề cương; một trang chưa có nhãn vẫn có thể cung cấp lời giải đúng. Vì thế metrics phải được đọc cùng context thực tế. Các trang trong một nhãn nhiều phần cũng có thể là bằng chứng bổ sung hoặc nguồn thay thế; không dùng Recall trang để tự động suy mức đầy đủ của câu trả lời.')
    p('Mỗi chiến lược dùng cùng corpus, embedding v2 512 chiều, IndexFlatIP, candidate_k = 8 và RRF k = 60; final_k = 3. Sáu cấu hình được chạy với Hybrid, Semantic và Keyword Search, tạo 270 dòng. Thời gian truy xuất là trung vị ba lần chạy mỗi câu, gồm mã hóa query khi phương pháp cần embedding, loại thời gian tải mô hình và xây chỉ mục. CPU Windows, Python '+meta['python']+', Torch 4 luồng; model load và OCR được ghi riêng trong run_metadata.json. Thời gian phụ thuộc tải máy và chỉ có giá trị tham khảo.')
    h('4.2. Định nghĩa chỉ số theo đúng Top-3 chunk')
    p('Gọi G là tập trang GT và T là tập trang duy nhất xuất hiện trong đúng ba chunk đầu. Đặt H = |T ∩ G|. Khi đó Precision@3 = H/3, Recall@3 = H/|G| và Hit@3 bằng 1 nếu H > 0. Không truy xuất thêm để bù trang trùng. Mỗi trang chỉ nhận relevance một lần tại thứ hạng chunk đầu tiên; các bản lặp không được nâng điểm. Cách tính này chủ ý phản ánh chi phí chiếm chỗ trong context.')
    p('MRR@3 là nghịch đảo thứ hạng chunk chứa trang GT đầu tiên, hoặc 0 khi không có trong Top-3. nDCG@3 dùng relevance nhị phân theo trang lần đầu, chiết khấu 1/log₂(rank + 1) và chuẩn hóa theo min(3, |G|). Nếu một câu chỉ có một trang GT, Precision@3 tối đa là 1/3 ngay cả khi tìm đúng trang; Recall@3 mới có thể đạt 1. Do đó không diễn giải Precision 0,333 của câu này là chỉ trả lời đúng một phần ba nội dung. Tính đủ và citation được đánh giá riêng ở Chương 5.')

    # 9: chunk stats and token limitations.
    report.page(); h('4.3. Số lượng chunk và giới hạn đầu vào embedding')
    report.table_caption('Bảng 4.1. Thống kê chunk và đầu vào vượt giới hạn mô hình')
    table(['Cấu hình','Số chunk','TB ký tự','Nhỏ nhất','Lớn nhất','Vượt 128 token'],[
        [SHORT[r['Strategy']],r['Number of chunks'],fmt(r['Average length'],1),r['Minimum length'],r['Maximum length'],r['chunks_exceeding_model_limit']]
        for r in stats
    ],[2.7,2.1,2.8,2.1,2.1,4.7],11)
    p('Nguồn bảng: chunk_statistics.csv; “vượt128” là số chunk có độ dài tokenizer lớn hơn model_max_seq_length, không phải số ký tự. F500 tạo 162 chunk và R500 tạo 167 chunk. Khi tăng lên 1000/200, số lượng giảm còn 88 và 89. Semantic tạo 103 chunk; Page giữ 46 trang thành 46 chunk. Chênh lệch số lượng cho thấy không thể chỉ so cùng Top-3 mà bỏ qua độ dài context và tỷ lệ trùng lặp.')
    p('Recursive 500/100 có trung bình 404,9 ký tự, thấp hơn Fixed-size 435,6 vì ưu tiên ranh giới văn bản. Với corpus gồm mã nguồn, tiêu đề, slide ít chữ và trang nhiều đoạn ngắn, splitter có thể tạo những chunk rất ngắn. Semantic có đoạn nhỏ nhất 8 ký tự; đây có thể là phần dư cuối trang, không mâu thuẫn với điều kiện min_chars dùng cho quyết định đổi chủ đề. Các đoạn ngắn cần được kiểm tra trước khi coi đó là một đơn vị kiến thức có ý nghĩa.')
    p('Giới hạn 128 token là vấn đề nổi bật: R1000 có 79/89 chunk vượt giới hạn; Page có 38/46. Ngay cả F500 có 130/162 chunk vượt giới hạn. Tiếng Việt, code và văn bản OCR có thể được tokenizer chia thành nhiều subword; vì vậy 500 ký tự không bảo đảm vừa 128 token. Vector của đoạn dài bị giới hạn bởi phần mô hình thực đọc, trong khi BM25 và context vẫn dùng văn bản đầy đủ. Điều này có thể tạo lợi thế tương đối cho tìm kiếm từ khóa trên corpus hiện tại, nhưng chưa đủ để khẳng định nguyên nhân nếu không có thí nghiệm kiểm soát bổ sung.')
    h('4.4. Cách đọc ảnh hưởng của kích thước và overlap')
    p('Đoạn nhỏ giúp tập trung vào một ý nhưng có thể tách công thức khỏi giải thích hoặc cắt phần thân hàm khỏi khai báo tham số. Đoạn lớn giữ nhiều ngữ cảnh hơn nhưng có thể pha chủ đề, tăng chi phí context và vượt giới hạn embedding. Overlap giảm đứt ý tại ranh giới, đồng thời tạo nhiều đoạn cùng trang tranh vị trí Top-K. Page-based tránh lặp trong một trang nhưng độ dài không đồng đều; một trang nhiều sơ đồ không tương đương một trang giáo trình nhiều chữ.')
    p('Bảng thống kê là mô tả cấu trúc dữ liệu, chưa phải xếp hạng chất lượng. Để chọn cấu hình cần kết hợp metrics truy xuất, mức đủ bằng chứng và câu trả lời thực. Hướng cải tiến trực tiếp là thử splitter theo token hoặc giảm kích thước theo giới hạn mô hình, bổ sung khử trùng lặp context, sau đó chạy lại trên cùng bộ nhãn. Báo cáo hiện chưa coi các hướng này là kết quả đã đạt.')

    # 10: primary hybrid comparison.
    report.page(); h('4.5. So sánh sáu cấu hình với Hybrid Search')
    report.table_caption('Bảng 4.2. Trung bình 15 câu với Hybrid Search; P = Precision, R = Recall')
    table(['Cấu hình','P@3','R@3','Hit@3','MRR@3','nDCG@3','ms','Context ký tự'],[
        [SHORT[s],*[fmt(hybrid[s][x]) for x in ['Precision@3','Recall@3','Hit@3','MRR@3','nDCG@3']],fmt(hybrid[s]['retrieval_time_ms'],1),fmt(hybrid[s]['context_chars'],0)] for s in STRATEGIES
    ],[2,1.7,1.7,1.7,2,2.2,1.7,3.5],10.5)
    report.image(recall_chart,6.4); report.caption('Hình 4.1. Recall@3 trung bình theo cấu hình chunking; cùng Hybrid Search')
    p('R1000 đạt Recall@3 và nDCG@3 cao nhất trong nhóm Hybrid của thí nghiệm này. So với R500, Recall tăng từ '+fmt(hybrid[STRATEGIES[1]]['Recall@3'])+' lên '+fmt(hybrid[STRATEGIES[3]]['Recall@3'])+', nhưng context trung bình tăng từ '+fmt(hybrid[STRATEGIES[1]]['context_chars'],0)+' lên '+fmt(hybrid[STRATEGIES[3]]['context_chars'],0)+' ký tự. Vì vậy tăng độ bao phủ đi kèm tăng lượng văn bản LLM phải xử lý. F1000 cũng cải thiện so với F500 về Recall, song kết quả không chứng minh tăng kích thước sẽ tiếp tục có lợi ở mọi mức.')
    p('Semantic không đứng đầu trong nhóm Hybrid; Page có context lớn nhất nhưng Recall không cao nhất. Kết quả phù hợp với việc giữ nguyên trang hoặc chia theo ý nghĩa đều cần được kiểm tra trên bố cục tài liệu cụ thể. Hit@3 của nhiều cấu hình bằng nhau cũng không có nghĩa chất lượng tương đương: chỉ cần một trang liên quan là có Hit, trong khi câu nhiều thành phần vẫn thiếu các trang còn lại. Chênh lệch nhỏ giữa các cấu hình trên 15 câu cần được diễn giải thận trọng; chưa có tập kiểm thử độc lập hoặc khoảng tin cậy để kết luận ưu thế tổng quát.')

    # 11: ablation and query types.
    report.page(); h('4.6. Đối chứng phương pháp truy xuất')
    report.table_caption('Bảng 4.3. Recall@3 của ba phương pháp trên cùng bộ câu hỏi')
    table(['Cấu hình','BM25 R@3','Semantic R@3','Hybrid R@3'],[
        [SHORT[s],*[fmt(all_methods[(s,m)]['Recall@3']) for m in ['Keyword Search','Semantic Search','Hybrid Search']]] for s in STRATEGIES
    ],[4,4.1,4.2,4.2],11)
    p('BM25 với Semantic Chunking đạt Recall@3 = 0,744 và Precision@3 = 0,422, cao nhất trong 18 tổ hợp cấu hình/phương pháp. Hybrid trên cùng chunk đạt Recall 0,611. RRF chỉ hợp nhất thứ hạng, không biết bảng nào đúng cho từng câu; đưa ứng viên semantic kém phù hợp vào phần đầu có thể làm giảm chất lượng. Do đó lý do chọn Hybrid là kết hợp hai tín hiệu bổ trợ và phù hợp định hướng đề tài, không phải giả định Hybrid luôn vượt từng nhánh riêng.')
    p('Semantic Search độc lập có Recall thấp hơn BM25 ở cả sáu cấu hình trong bộ này. Corpus chứa nhiều thuật ngữ kỹ thuật lặp lại, code và lỗi OCR; đồng thời nhiều chunk vượt đầu vào 128 token. Đây là các giả thuyết giải thích cần kiểm tra bằng thí nghiệm tiếp, không phải phép phân rã nhân quả đã thực hiện. Kết quả đối chứng được giữ đầy đủ trong summary.csv thay vì chỉ chọn dòng tốt cho phương án chính.')
    h('4.7. Kết quả theo loại câu hỏi')
    report.table_caption('Bảng 4.4. Recall@3 theo nhóm câu hỏi; mỗi nhóm n = 5')
    table(['Cấu hình Hybrid','Từ khóa R@3','Ngữ nghĩa R@3','Nhiều thông tin R@3'],[
        [SHORT[s],*[fmt(typed[(s,t)]['Recall@3']) for t in ['Keyword','Semantic','Multi-information']]] for s in STRATEGIES
    ],[3.5,3.8,4,5.2],11)
    p('Nhóm nhiều thông tin nhìn chung khó hơn nhóm từ khóa. Mỗi câu có thể cần nhiều trang và ba vị trí context phải phân bổ cho các ý khác nhau. Cấu hình tăng kích thước có thể giữ được nhiều ý trong cùng chunk, nhưng vẫn có nguy cơ lấy hai đoạn cùng trang hoặc ưu tiên trang giới thiệu. Mỗi nhóm chỉ gồm năm câu, nên trung bình theo nhóm nhạy với một trường hợp. Bộ câu hỏi hiện giúp phát hiện lỗi và so sánh bước đầu; chưa đủ để đại diện mọi nhu cầu học tập.')

    # 12: three required cases.
    report.page(); h('CHƯƠNG 5. PHÂN TÍCH VÀ KẾT LUẬN',1)
    h('5.1. Trường hợp tốt, thất bại và khác biệt chiến lược')
    case_rows=[]
    for query,strategy in [('K01',STRATEGIES[3]),('M05',STRATEGIES[3]),('M02',STRATEGIES[0]),('M02',STRATEGIES[3])]:
        r=context_for(contexts,strategy,query)
        case_rows.append([query+' / '+SHORT[strategy],pages_text(r),fmt(r['Recall@3']),fmt(r['MRR@3'])])
    report.table_caption('Bảng 5.1. Bằng chứng truy xuất của ba trường hợp phân tích')
    table(['Câu / cấu hình','Top-3 thực tế, theo thứ hạng','R@3','MRR@3'],case_rows,[3.1,9.8,1.8,1.8],10.5)
    p('Ký hiệu tài liệu theo Bảng 3.1; số sau dấu # là chunk_id trong chỉ mục tương ứng. Mã chunk chỉ so sánh được trong cùng cấu hình; không coi #17 ở hai chiến lược là cùng một nội dung.')
    p('Ca tốt K01 hỏi bước dịch khi chunk_size 500 và overlap 100. R1000 truy xuất được code B4-Code trang 2 chứa công thức và trả lời step = 500 - 100 = 400, đạt đúng/đủ 5/5. Ngược lại, R500 từ chối vì các đoạn dừng trước công thức, dù có slide trang 5 và Recall trang bằng 1. F500 chỉ nêu các vị trí sơ đồ mà chưa suy ra kết quả. Như vậy tìm đúng trang chưa đủ; phải xem dòng bằng chứng nằm trong chính chunk được đưa vào context.')
    p('Ca thất bại M05 hỏi tổng số câu đánh giá, ba nhóm và các metrics. Cả sáu cấu hình đều bỏ lỡ Project trang 4 mục 3.4 quy định 15 câu, chia 5/5/5 và Precision@3, Recall@3. Context bị hút sang trang 5, trang 7 hoặc slide kế hoạch. Một số output từ chối; số khác nêu đúng yêu cầu ba câu nhiều thành phần hoặc ví dụ nhưng thiếu đáp án chính. R1000 nhận đúng/đủ 2/1 trên thang 5. Citation đúng cho ý phụ không chứng minh câu trả lời đủ; không được diễn giải “context thiếu” thành toàn tài liệu không có thông tin.')
    p('Ca khác biệt M02 yêu cầu chuỗi BM25, FAISS, RRF, Top-K và context. F500 lấy hai chunk cùng Project trang 4 nên Recall trang chỉ 1/3; R500 lấy thêm B4 trang 9 nên đạt 2/3. Bốn cấu hình còn lại đạt 1. Output F500/R500 vẫn nêu phần lớn pipeline nhưng thiếu giải thích RRF theo thứ hạng, điểm đầy đủ 4/5. R1000 lấy thêm công thức k = 60 ở B3 trang 5, trả lời đủ các bước và gắn nguồn theo ý, đạt 5/5. Recall trang là bằng chứng bổ trợ, không thay việc đọc output.')
    p('Ba ca được chọn để quan sát ba dạng hành vi, không phải mẫu ngẫu nhiên dùng ước lượng độ chính xác. Toàn bộ đoạn truy xuất và câu trả lời có request hash được lưu để người đọc kiểm tra lại. Khi một nguồn không có nhãn GT nhưng chứa ý đúng, phần phân tích ghi nhận giới hạn nhãn thay vì tự sửa metrics sau khi xem kết quả.')

    # 13: multi-part evidence + scored answer quality.
    report.page(); h('5.2. Câu hỏi nhiều thành phần và chất lượng câu trả lời')
    report.table_caption('Bảng 5.2. Ba câu nhiều thành phần và các chunk được chọn')
    table(['Câu / yêu cầu tổng hợp','Top-3 R1000 Hybrid thực tế','R@3'],[
        [q+' / '+description,pages_text(context_for(contexts,STRATEGIES[3],q)),fmt(context_for(contexts,STRATEGIES[3],q)['Recall@3'])]
        for q,description in [('M01','Fixed-size với Recursive; cách cắt, overlap, ngữ cảnh'),('M02','BM25, FAISS, RRF, Top-K, context và chunk_id'),('M03','Tách câu, embedding, distance, percentile và giới hạn')]
    ],[6,8.7,1.8],10.5)
    p('Ba câu trên yêu cầu phối hợp nhiều ý có vị trí bằng chứng khác nhau. M01 dựa vào trang 5 và 6 của B4; M02 nối kiến trúc tìm kiếm với yêu cầu metadata; M03 cần phần tách câu và code xác định breakpoint. Bảng ghi đúng Top-3, kể cả khi thiếu trang hoặc có trùng; việc thiết kế câu nhiều thành phần không đồng nghĩa retriever đã lấy đủ thông tin cho nó.')
    p('Chất lượng được chấm trên K01, M02 và M05 qua sáu cấu hình Hybrid, tổng 18 output thành công trong answers_final.jsonl. Cùng Gemini 3.5 Flash Lite và temperature 0 được dùng; các lỗi dịch vụ 503 được giữ riêng, không tính vào mẫu. Tác nhân AI đối chiếu answer, context và trang PDF bằng bốn thang 1-5: đúng, đủ, bám nguồn, citation. Đây là một lượt kiểm định nội dung, chưa có hai giám khảo độc lập; học viên cần đọc lại khi nghiệm thu.')
    quality_rows=[]
    for strategy in STRATEGIES:
        group=[r for r in scored if r['strategy']==strategy]
        if group:
            citation_group=[r for r in group if str(r.get('citation_accuracy_1to5','')).strip()]
            quality_rows.append([SHORT[strategy],str(len(group)),*[fmt(mean(float(r[c]) for r in group),2) for c in ['correctness_1to5','completeness_1to5','groundedness_1to5']],fmt(mean(float(r['citation_accuracy_1to5']) for r in citation_group),2)+' (n='+str(len(citation_group))+')'])
        else: quality_rows.append([SHORT[strategy],'0','Chưa chấm','Chưa chấm','Chưa chấm','Chưa chấm'])
    report.table_caption('Bảng 5.3. Điểm câu trả lời; n ở cột citation là số output có thể chấm')
    table(['Cấu hình','n','Đúng /5','Đủ /5','Bám nguồn /5','Citation /5'],quality_rows,[3,1,2.7,2.7,3.5,3.6],10.5)
    p(('Bản nháp nội bộ hiện có '+str(len(pairs))+'/18 cặp được chấm; chưa dùng bảng này để kết luận cuối. ' if draft and len(pairs)!=18 else '')+'Đúng/đủ/bám nguồn lấy trung bình n=3; citation chỉ tính 16 output có trích dẫn. Hai output thuần từ chối (K01 R500, M05 F1000) được ghi N/A, không ép thành 1 hoặc 5. Mọi cấu hình đều thất bại M05; R1000 và Semantic đạt đầy đủ trung bình 3,67/5. Bám nguồn 5 vẫn đi cùng đúng/đủ thấp nếu từ chối hợp lý khi thiếu context. Không xếp hạng tổng quát từ ba ca được chọn sau khi xem retrieval.')

    # 14: engineering validation, limitations and conclusion.
    report.page(); h('5.3. Kiểm chứng cài đặt và hạn chế')
    p('Có 22 kiểm tra tự động đạt, bao phủ làm sạch PDF, metadata theo vị trí, nhận diện mục, giới hạn chunk, thống nhất BM25/FAISS, RRF, metrics với trang trùng và CSV không hợp lệ. AppTest kiểm tra trạng thái hỏi đáp, đổi trang nguồn và lưu điểm chấm. Những kiểm tra này xác nhận logic và luồng thao tác; chất lượng truy xuất vẫn dựa vào mô hình thật. Tình trạng kết nối Gemini và lỗi API được ghi riêng; một lần lỗi dịch vụ không được tính là câu trả lời sai nội dung.')
    p('Hạn chế dữ liệu gồm quy mô 6 PDF, nội dung học phần lặp lại giữa nhiều bản và bộ 15 câu do dự án xây dựng. Có 17 trang dùng OCR và một số heading cần nhận diện riêng để tránh nhiễu sơ đồ. Việc sửa metadata chỉ làm rõ truy vết, không tự cải thiện text OCR hay vector. Nhãn trang chưa đầy đủ khiến metrics có thể đánh giá thấp các nguồn đúng chưa được chú giải; đồng thời một trang được gán đúng không bảo đảm mọi chunk trên trang đều là bằng chứng.')
    p('Hạn chế mô hình quan trọng là cắt đầu vào ở 128 token; nhiều chunk vượt mức này, nhất là 1000/200 và Page. Chưa có đối chứng theo token, reranker hoặc phép đo đóng góp độc lập của OCR. Giao diện và FAISS hiện dùng bộ nhớ phiên, chưa chứng minh dung lượng tối đa, độ bền lưu trữ hay khả năng nhiều người truy cập. Latency đo trên máy hiện tại, không gồm chi phí và thời gian sinh LLM trong bảng retrieval.')
    h('5.4. Kết luận và hướng phát triển')
    p('Dự án đã xây dựng pipeline PDF theo trang, làm sạch/OCR, nhiều cách chunking, embedding, BM25/FAISS, RRF và sinh câu trả lời có citation; cung cấp công cụ duyệt nguồn và đánh giá có thể chạy lại. Trong sáu cấu hình Hybrid, R1000 cho độ bao phủ nhãn cao nhất ở tập thử hiện tại. Tuy nhiên đối chứng BM25 với Semantic Chunking đạt Recall cao hơn, nên kết luận phù hợp là chọn cấu hình theo corpus và nhiệm vụ, không mặc định Hybrid hoặc Semantic Chunking luôn tốt nhất.')
    p('Chất lượng đầu ra phụ thuộc chuỗi liên hoàn: đọc đúng tài liệu, giữ đúng vị trí, truy xuất đủ bằng chứng và diễn đạt bám nguồn. Trường hợp K01 cho thấy điểm trang cao vẫn có thể thiếu công thức trong chunk; M05 cho thấy thiếu một nguồn làm hỏng câu hỏi nhiều ý. Vì vậy việc lựa chọn chiến lược cần kết hợp metrics, context và câu trả lời được chấm, cùng thông tin về độ dài và giới hạn mô hình.')
    p('Các bước tiếp theo nên ưu tiên mở rộng và chú giải lại tập câu hỏi độc lập, chia đoạn theo token phù hợp embedding, thử khử trùng lặp hoặc reranking và đo lại trên cùng điều kiện. Có thể cải thiện OCR theo bố cục, cho người dùng xác nhận heading, lưu chỉ mục theo hash tài liệu và cache kết quả. Mỗi cải tiến cần có baseline, log và nguồn kiểm tra trước khi đưa thành tuyên bố hiệu quả.')

    # 15: reproducibility and formal bibliography.
    report.page(); h('TÁI LẬP VÀ TÀI LIỆU THAM KHẢO',1)
    p('Mã nguồn và dữ liệu đánh giá được đặt trong cùng dự án. Cài requirements.txt trong môi trường Python 3.10-3.12; trên Windows chạy scripts/setup_ocr.ps1 để chuẩn bị OCR portable nếu chưa có Tesseract. API key lưu trong .env theo .env.example, không chép vào báo cáo. Chạy ứng dụng bằng streamlit run app.py. Các câu hỏi và nhãn ở evaluation/questions.csv; các PDF đầu vào ở data/sample_corpus/.',size=11.5,align=WD_ALIGN_PARAGRAPH.LEFT)
    p('Tái lập retrieval: .venv/Scripts/python.exe scripts/run_experiments.py --tesseract .tools/tesseract/tesseract.exe --repeats 3 --threads 4. Chỉ dùng --pages-cache evaluation/results/pages.json khi hash PDF và cấu hình OCR khớp. Có thể cần --allow-download khi mô hình chưa được tải. Script không gọi LLM. Chạy tests bằng .venv/Scripts/python.exe -m unittest discover -s tests -v.',size=11.5,align=WD_ALIGN_PARAGRAPH.LEFT)
    p('Bằng chứng: retrieval_results.csv (270 dòng), summary.csv, summary_by_query_type.csv, chunk_statistics.csv, corpus_summary.csv, contexts.jsonl và run_metadata.json trong evaluation/results/. Câu trả lời cuối, hash và đánh giá ở answers_final.jsonl, answer_quality_review.csv cùng ANSWER_QUALITY_REVIEW.md; answers.jsonl giữ lịch sử gọi API. File gốc giúp phân biệt thay đổi thuật toán, metadata và biến động dịch vụ.',size=11.5,align=WD_ALIGN_PARAGRAPH.LEFT)
    p('TÀI LIỆU THAM KHẢO',True,12)
    refs=[
        '[1] Trường Đại học Giao thông Vận tải. Project Chuyên đề Công nghệ thông tin: Xây dựng hệ thống Hybrid RAG với các chiến lược Chunking. Hà Nội, 2026, tr.3-5,9. Kèm bài giảng và notebook Buổi 2-4 do người dùng cung cấp.',
        '[2] Lewis, Patrick, et al. “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.” Advances in Neural Information Processing Systems 33 (2020). https://arxiv.org/abs/2005.11401.',
        '[3] Reimers, Nils, and Iryna Gurevych. “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.” EMNLP-IJCNLP, 2019. https://arxiv.org/abs/1908.10084.',
        '[4] Cormack, Gordon V., Charles L. A. Clarke, and Stefan Büttcher. “Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods.” SIGIR 2009, 758-759. https://doi.org/10.1145/1571941.1572114.',
        '[5] Meta / FAISS. “MetricType and distances”; “Faiss indexes.” https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances; https://github.com/facebookresearch/faiss/wiki/Faiss-indexes. Truy cập 08/12/2026.',
        '[6] Sentence Transformers. “Pretrained Models”; model card distiluse-base-multilingual-cased-v2. https://sbert.net/docs/sentence_transformer/pretrained_models.html; https://huggingface.co/sentence-transformers/distiluse-base-multilingual-cased-v2. Truy cập 08/12/2026.',
        '[7] Tesseract OCR. Tesseract 5.5.3 và tessdata_fast. https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.3; https://github.com/tesseract-ocr/tessdata_fast. Truy cập 08/12/2026. Phiên bản và SHA256 xem docs/OCR_SETUP.md.',
    ]
    for reference in refs: p(reference,size=10.5,after=4,align=WD_ALIGN_PARAGRAPH.LEFT)
    path = (TMP / 'Bao_cao_Project_1_Hybrid_RAG_draft.docx') if draft else (OUTPUT / 'Bao_cao_Project_1_Hybrid_RAG.docx')
    report.doc.save(path)
    source_names=['summary.csv','summary_by_query_type.csv','chunk_statistics.csv','corpus_summary.csv','contexts.jsonl','run_metadata.json']
    if quality_path.exists(): source_names.append('answer_quality_review.csv')
    if (RESULTS/'answers_final.jsonl').exists(): source_names.extend(['answers_final.jsonl','ANSWER_QUALITY_REVIEW.md'])
    record={'docx':str(path),'draft':draft,'word_count_whitespace':len(' '.join(report.words).split()),
            'scored_pairs':len(pairs),'source_sha256':{name:hashlib.sha256((RESULTS/name).read_bytes()).hexdigest() for name in source_names}}
    (TMP / 'build_manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False))
    return path


def export_pdf(docx):
    pdf=docx.with_suffix('.pdf')
    script=TMP / 'export_report.ps1'
    script.write_text(r'''param([string]$InputDocx,[string]$OutputPdf)
$ErrorActionPreference='Stop'
$reportWord=New-Object -ComObject Word.Application
$reportWord.Visible=$false
$reportWord.DisplayAlerts=0
$reportDocument=$null
try {
 $reportDocument=$reportWord.Documents.Open($InputDocx,$false,$false)
 $reportDocument.Fields.Update() | Out-Null
 foreach($toc in $reportDocument.TablesOfContents){$toc.Update()}
 $reportDocument.Repaginate()
 foreach($toc in $reportDocument.TablesOfContents){$toc.UpdatePageNumbers()}
 $reportDocument.Save()
 Write-Output ('Pages: '+$reportDocument.ComputeStatistics(2))
 $reportDocument.ExportAsFixedFormat($OutputPdf,17)
} finally {
 if($null -ne $reportDocument){$reportDocument.Close(0)}
 $reportWord.Quit()
}
''',encoding='utf-8-sig')
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script),str(docx),str(pdf)],check=True,timeout=120)
    return pdf


def render_pdf(pdf):
    destination=TMP / ('render_draft' if 'draft' in pdf.stem else 'render_final')
    destination.mkdir(parents=True,exist_ok=True)
    subprocess.run([str(POPPLER / 'pdftoppm.exe'),'-r','110','-png',str(pdf),str(destination/'page')],check=True,capture_output=True,timeout=120)
    from pypdf import PdfReader
    reader=PdfReader(pdf); texts=[page.extract_text() for page in reader.pages]
    (destination/'pages_text.json').write_text(json.dumps(texts,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pdf':str(pdf),'pages':len(texts),'page_characters':[len(t) for t in texts],'render_dir':str(destination)},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--export',action='store_true')
    parser.add_argument('--render',action='store_true')
    arguments=parser.parse_args()
    file=create_report(arguments.draft)
    if arguments.export or arguments.render:
        pdf=export_pdf(file)
        if arguments.render: render_pdf(pdf)
