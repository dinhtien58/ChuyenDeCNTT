# -*- coding: utf-8 -*-
"""Tạo câu trả lời RAG bằng Gemini, không hard-code API key."""

import os

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def describe_gemini_error(exc: Exception) -> str:
    """Give actionable diagnostics without exposing request URLs or credentials."""
    current = exc
    seen = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if getattr(current, "winerror", None) == 10013 or "10013" in str(current):
            return (
                "Windows đang chặn kết nối mạng của Python (WinError 10013). "
                "Kiểm tra quyền kết nối HTTPS của Python trong firewall/phần mềm bảo mật "
                "và cấu hình VPN/proxy. Sau khi kết nối được, hãy thử lại câu hỏi."
            )
        current = current.__cause__ or current.__context__
    code = str(getattr(exc, "code", ""))
    if code == "404":
        return "Mô hình không khả dụng (404). Đổi trường Gemini model sang mô hình được tài khoản hỗ trợ, ví dụ gemini-3.5-flash-lite."
    if code in {"401", "403"}:
        return "Gemini từ chối xác thực hoặc quyền truy cập. Kiểm tra API key và quyền của project."
    if code == "429":
        return "Gemini đã chạm giới hạn lượt gọi/quota (429). Kiểm tra quota và thử lại sau."
    if code in {"500", "502", "503", "504"}:
        return f"Dịch vụ Gemini tạm thời không sẵn sàng ({code}). Hãy thử lại sau hoặc chọn mô hình khác."
    if isinstance(exc, (ValueError,)):
        return "Kiểm tra API key, tên mô hình và nội dung câu hỏi."
    return "Không kết nối được hoặc yêu cầu Gemini thất bại. Kiểm tra kết nối mạng, proxy và tên mô hình rồi thử lại."


def build_rag_prompt(question: str, context: str) -> str:
    return f"""
Bạn là trợ lý học tập, trả lời câu hỏi dựa trên tài liệu được cung cấp.

QUY TẮC BẮT BUỘC:
1. Chỉ sử dụng thông tin có trong CONTEXT.
2. Không tự bổ sung kiến thức bên ngoài tài liệu.
3. Nếu CONTEXT không đủ để trả lời, hãy nói rõ: "Tài liệu hiện có chưa cung cấp đủ thông tin để kết luận."
4. Trả lời bằng tiếng Việt, giải thích rõ ràng, có cấu trúc.
5. Với mỗi ý quan trọng, gắn trích dẫn theo định dạng:
   [Nguồn: tên_file.pdf, trang PDF X, mục Y].
6. Không tự tạo tên tài liệu, số trang, chương hoặc mục.
7. Nếu các đoạn tài liệu có thông tin khác nhau, hãy nêu rõ sự khác biệt thay vì tự hòa giải.

CONTEXT:
{context}

CÂU HỎI:
{question}

CÂU TRẢ LỜI:
""".strip()


def generate_answer(
    question: str,
    context: str,
    api_key: str | None = None,
    model_name: str = DEFAULT_GEMINI_MODEL,
) -> str:
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "Chưa cấu hình GEMINI_API_KEY. Hãy nhập API key trong ứng dụng "
            "hoặc đặt biến môi trường GEMINI_API_KEY."
        )

    from google import genai
    from google.genai import types

    prompt = build_rag_prompt(question, context)
    with genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60000)) as client:
        response = client.models.generate_content(
            model=model_name.strip(),
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0),
        )
    return response.text or "Mô hình không trả về nội dung."
