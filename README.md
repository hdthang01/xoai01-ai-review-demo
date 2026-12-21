# 🥭 XOAI01 — Trợ lý AI Rà soát Quyết định Sản xuất (Demo 5 Bước)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hdthang01/xoai01-ai-review-demo/blob/main/colab_runner.ipynb)

Hệ thống demo trợ lý AI rà soát quyết định cho bài toán **`XOAI01` (Đơn hàng 25 tấn xoài Cát Chu)**, bám sát quy trình thực nghiệm **5 bước**:
1. Tiếp nhận tình huống (`BAI_TOAN`).
2. Xác lập phương án ban đầu (A/B/C) & phân ngẫu nhiên **1:1 theo tầng** vào **Nhóm AI** hoặc **Nhóm đối chứng**.
3. Rà soát quyết định:
   - *Nhóm AI:* Sinh **đúng 3 câu hỏi rà soát** theo lập luận + hỏi đáp tính toán / nhận diện dữ kiện thiếu (**tuyệt đối không chọn thay A/B/C**).
   - *Nhóm đối chứng:* Tự rà soát theo 3 câu hỏi cố định.
4. Khóa/đóng công cụ AI & xác lập phương án cuối cùng.
5. Đánh giá mức thông hiểu dữ kiện (5 câu hỏi trắc nghiệm) & lưu log (`experiment_logs.csv`, `experiment_logs.json`).

---

## Cấu trúc thư mục

```text
xoai01-ai-review-demo/
├── colab_runner.ipynb      # Notebook mỏng để chạy & hot-reload trên Google Colab (T4 GPU)
├── requirements.txt        # Thư viện cài thêm trên Colab
├── src/
│   ├── data_xoai01.py      # Bối cảnh BAI_TOAN, SYSTEM_PROMPT, 123 mẫu & đọc Excel
│   ├── guardrails.py       # Bộ lọc trung lập (cấm gợi ý A/B/C) & 8 ca kiểm thử tự động
│   ├── model_engine.py     # Load Qwen2.5-7B 4-bit, Fine-tune QLoRA (assistant-only loss)
│   └── app_gradio.py       # Giao diện Web Demo 5 Bước (Gradio 4/5/6)
└── README.md
```

---

## Quy trình chạy & Debug nóng trên Google Colab (không copy-paste code)

1. Mở `colab_runner.ipynb` trên **Google Colab**, bật **Runtime → Change runtime type → T4 GPU**.
2. Chạy lần lượt **Ô 1 → Ô 4**:
   - Lần đầu tiên: **Ô 4** tự mount Google Drive, train QLoRA và lưu adapter vào `MyDrive/XOAI01_AI_Demo/xoai01_lora_adapter`.
   - Các phiên Colab sau: giữ mặc định `FORCE_RETRAIN = False`, **Ô 4** sẽ tự nạp lại model đã lưu trong Drive (chỉ mất vài giây, không cần train lại). Khi muốn train lại (ví dụ cập nhật dữ liệu khảo sát thật), đổi `FORCE_RETRAIN = True`.
3. Mỗi khi code dưới local được sửa và `git push` lên GitHub:
   - Chỉ cần bấm chạy lại **Ô 5** (test lại logic/guardrails) hoặc **Ô 6** (cập nhật giao diện Web Demo 5 bước).
   - Hệ thống tự chạy `git pull` + `importlib.reload(...)` trong **~2–3 giây**, **không phải tải lại model 7B**.
4. *(Tùy chọn)* Chạy **Ô 7** để nén `.zip` và tải adapter LoRA về máy cá nhân.
