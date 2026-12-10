"""Validate and consolidate the source-based AI reviews; never invent scores."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evaluation/svd/results"
FIELDS = ["query_id", "strategy", "correctness_1to5", "completeness_1to5", "groundedness_1to5", "citation_accuracy_1to5", "evidence", "request_sha256"]


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def main():
    answers = read(RESULTS / "answers_final.jsonl")
    expected = {(x["query_id"], x["strategy"]): x for x in answers}
    rows = read(RESULTS / "review_KS.jsonl") + read(RESULTS / "review_M.jsonl")
    actual = {(x["query_id"], x["strategy"]): x for x in rows}
    if len(rows) != 30 or len(actual) != 30 or set(actual) != set(expected):
        raise ValueError("Exactly 30 matching, unique answer/review pairs are required.")
    ordered = []
    for answer in answers:
        row = actual[(answer["query_id"], answer["strategy"])]
        if row["request_sha256"] != answer["request_sha256"] or not row["evidence"].strip():
            raise ValueError("Review hash or evidence is invalid.")
        for field in FIELDS[2:6]:
            if field == "citation_accuracy_1to5" and row[field] == "":
                continue
            if not 1 <= float(row[field]) <= 5:
                raise ValueError("Score outside 1-5 range.")
        ordered.append(row)
    with (RESULTS / "answer_quality_review.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(ordered)
    (RESULTS / "ANSWER_QUALITY_REVIEW.md").write_text(
        "# Kiểm định nội dung câu trả lời SVD\n\n"
        "Ngày 10/12/2026. Đây là kiểm định một lượt bằng tác nhân AI, không phải đánh giá của giảng viên hoặc nghiên cứu liên giám khảo. "
        "Hai tác nhân đọc các phần khác nhau của bộ câu hỏi, không phải hai người chấm độc lập cùng một mẫu.\n\n"
        "Phạm vi: 15 câu x hai cấu hình Hybrid F500 và F1000, 30 output thành công. "
        "Chọn F1000 theo Recall@3 rồi nDCG@3 và độ dài context trên cùng bộ thử; không có tập kiểm thử độc lập. "
        "Không chấm lỗi dịch vụ như answer sai. Mỗi nhận xét gắn hash request thật.\n\n"
        "Đúng/đủ/bám nguồn/citation dùng thang 1-5 như phần hướng dẫn phụ lục trong báo cáo. "
        "Output thuần từ chối nhận đúng/đủ=1 nếu không đáp ứng nhiệm vụ; bám nguồn có thể=5 khi context thiếu bằng chứng; citation để trống N/A. "
        "Nguồn tương đương ngoài GT vẫn có thể hỗ trợ một answer đúng; retrieval đo reference-page coverage chưa exhaustive.\n\n"
        "Lưu ý K04: F500 tìm Bài3 trang9, trả lời được dù Recall theo trang51=0; F1000 từ chối. "
        "M03: F1000 tăng Recall từ0 lên1/3 nhưng cả hai vẫn từ chối vì thiếu phần còn lại. "
        "M05: các trang/text context tương đương nhưng output khác, không quy khác biệt này trực tiếp cho chunking. "
        "Bài3 trang51 có lỗi gọi v_i là trị riêng; phương trình và trang66 xác định đúng vectơ riêng.\n",
        encoding="utf-8",
    )
    print("Validated and consolidated 30 source-based reviews.")


if __name__ == "__main__":
    main()
