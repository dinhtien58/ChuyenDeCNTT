"""Presentation helpers for the learning workspace."""

import streamlit as st


def apply_theme():
    st.markdown("""
    <style>
    :root {--ink:#193b36; --muted:#647a74; --accent:#137c66;}
    .stApp {background:#f5f7f4; color:var(--ink);}
    .block-container {max-width:1320px; padding-top:2.2rem; padding-bottom:3rem;}
    [data-testid="stSidebar"] {background:#fff; border-right:1px solid #e1e8e2;}
    [data-testid="stSidebar"] .block-container {padding-top:1.5rem;}
    h1,h2,h3 {color:var(--ink); letter-spacing:-.035em;}
    .workspace-hero {background:#193e36; border-radius:22px; padding:36px 40px;
        color:#fff; margin:12px 0 25px; position:relative; overflow:hidden;}
    .workspace-hero:after {content:'?'; position:absolute; right:42px; top:-50px;
        font-size:240px; font-weight:800; color:#ffffff08; transform:rotate(15deg);}
    .workspace-hero h1 {color:#fff; font-size:2.55rem; margin:7px 0 12px; max-width:850px;}
    .workspace-hero p {color:#d0e5dc; max-width:700px; line-height:1.7; margin:0;}
    .eyebrow {font-size:.73rem; letter-spacing:.17em; font-weight:700; color:#b5dac8;}
    .brand {font-size:1.4rem; font-weight:800; color:#193e36; margin-bottom:4px;}
    .step-card {background:#fff; padding:24px; border:1px solid #e1e8e2;
        border-radius:16px; min-height:190px; margin:10px 0;}
    .step-card span {color:#137c66; font-size:.8rem; font-weight:700;}
    .step-card h3 {font-size:1.15rem; margin:12px 0 8px;}
    .step-card p {color:#647a74; font-size:.95rem; line-height:1.65;}
    [data-testid="stMetric"] {background:white; border:1px solid #e1e8e2;
        padding:18px 22px; border-radius:14px;}
    [data-baseweb="tab-list"] {gap:20px; border-bottom:1px solid #dce5dd; margin-bottom:18px;}
    [data-baseweb="tab"] {padding:14px 4px; font-weight:600;}
    .stButton button, .stDownloadButton button {border-radius:10px; min-height:42px;}
    [data-testid="stExpander"] {background:white; border-radius:12px;}
    @media(max-width:640px) {
        .workspace-hero {padding:25px 22px;}
        .workspace-hero h1 {font-size:1.9rem;}
        .workspace-hero:after {display:none;}
        [data-baseweb="tab-list"] {gap:10px;}
    }
    </style>
    """, unsafe_allow_html=True)


def render_header():
    st.caption("KHÔNG GIAN HỌC TẬP  /  TRỢ LÝ TÀI LIỆU")
    st.markdown("""
    <div class="workspace-hero">
      <div class="eyebrow">LEARNLENS · PROJECT 01</div>
      <h1>Hiểu sâu hơn từ tài liệu của bạn.</h1>
      <p>Đặt câu hỏi, kết nối kiến thức và kiểm tra từng nguồn trích dẫn.
      Một không gian để đọc có định hướng và học có căn cứ.</p>
    </div>
    """, unsafe_allow_html=True)


def render_welcome():
    st.subheader("Bắt đầu một phiên học tập")
    for col, number, title, description in zip(
        st.columns(3), ["01 / TÀI LIỆU", "02 / KHÁM PHÁ", "03 / KIỂM CHỨNG"],
        ["Thêm nguồn kiến thức", "Hỏi điều bạn muốn hiểu", "Trở về đúng trang nguồn"],
        ["Tải PDF ở thanh bên hoặc thử bộ tài liệu mẫu. Nhấn Chuẩn bị tài liệu để bắt đầu.",
         "Tra khái niệm, tìm ví dụ hoặc so sánh các nội dung trong giáo trình.",
         "Mở các đoạn liên quan, kiểm tra chương và trang; so sánh chất lượng truy xuất."],
    ):
        with col:
            st.markdown(f'<div class="step-card"><span>{number}</span><h3>{title}</h3><p>{description}</p></div>', unsafe_allow_html=True)
    st.caption("Yêu cầu dữ liệu đề 1: ít nhất 2 PDF, tổng nội dung khoảng 30 trang trở lên.")
