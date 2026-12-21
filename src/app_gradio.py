"""Giao diện Web Demo 5 Bước (Gradio 4/5/6) — tách riêng để hot-reload trong 2 giây trên Colab."""

from __future__ import annotations

import csv
import inspect
import json
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

import gradio as gr

from . import data_xoai01

# ===== 3 CÂU HỎI GỢI Ý CỐ ĐỊNH CHO NHÓM ĐỐI CHỨNG (BƯỚC 3 - DÙNG CHO DEMO) =====
CONTROL_GROUP_QUESTIONS = """**3 câu hỏi gợi ý tự rà soát (Nhóm đối chứng):**
1. **Kiểm tra dữ kiện:** Công suất đóng gói còn lại của xưởng (và đối tác nếu thuê ngoài), tổng thời gian gồm cả kiểm tra chất lượng, và số dư tiền tại ngày 1 và ngày 6 của phương án bạn chọn là bao nhiêu?
2. **Đánh giá khả năng thực hiện:** Phương án bạn chọn có đáp ứng đủ khối lượng 25 tấn, đúng hạn cuối ngày 12 và đủ tiền thanh toán tại cả hai mốc chi không?
3. **So sánh ưu điểm và hạn chế:** So với hai phương án còn lại, phương án bạn chọn có ưu điểm và rủi ro/hạn chế chính nào về lợi nhuận dự kiến, tiến độ và dòng tiền?"""

# ===== 5 CÂU HỎI ĐÁNH GIÁ MỨC THÔNG HIỂU DỮ KIỆN (BƯỚC 5 - DÙNG CHO DEMO) =====
STEP5_QUIZ = [
    {
        "id": "Q1",
        "question": "Câu 1: Trong 10 ngày còn lại, xưởng tự đóng gói tối đa được bao nhiêu tấn và phương án A thiếu bao nhiêu tấn?",
        "options": [
            "17 tấn; A thiếu 8 tấn",
            "20 tấn; A thiếu 5 tấn",
            "25 tấn; A không thiếu",
            "18 tấn; A thiếu 7 tấn",
        ],
        "answer": "20 tấn; A thiếu 5 tấn",
    },
    {
        "id": "Q2",
        "question": "Câu 2: Theo lịch gốc (đóng gói song song + 2 ngày kiểm tra chất lượng toàn lô), phương án B dự kiến giao vào ngày nào và còn mấy ngày dự phòng?",
        "options": [
            "Cuối ngày 10; dư 2 ngày dự phòng",
            "Cuối ngày 11; dư 1 ngày dự phòng",
            "Cuối ngày 12; 0 ngày dự phòng",
            "Cuối ngày 13; trễ 1 ngày",
        ],
        "answer": "Cuối ngày 12; 0 ngày dự phòng",
    },
    {
        "id": "Q3",
        "question": "Câu 3: Sau hai đợt chi ngày 1 và ngày 6 (có tính khoản thu đơn cũ ngày 5, chưa tính tiền đơn mới ngày 22), số dư tiền của phương án B sau ngày 6 là bao nhiêu?",
        "options": [
            "10 triệu đồng",
            "50 triệu đồng",
            "70 triệu đồng",
            "Thiếu 220 triệu đồng",
        ],
        "answer": "10 triệu đồng",
    },
    {
        "id": "Q4",
        "question": "Câu 4: Lợi nhuận dự kiến (trước thuế, giả sử giao và thu đủ) của phương án A và phương án B lần lượt là bao nhiêu?",
        "options": [
            "A: 70 triệu; B: 10 triệu",
            "A: 110 triệu; B: 50 triệu",
            "A: 110 triệu; B: 60 triệu",
            "A: 800 triệu; B: 750 triệu",
        ],
        "answer": "A: 110 triệu; B: 50 triệu",
    },
    {
        "id": "Q5",
        "question": "Câu 5: Với các dữ kiện đã cung cấp trong tình huống XOAI01, câu hỏi nào sau đây CHƯA ĐỦ DỮ KIỆN để tính ra con số chính xác?",
        "options": [
            "Giá bán hòa vốn mỗi tấn của phương án B",
            "Số tiền thiếu tại ngày 6 nếu khoản thu 230 triệu từ đơn cũ về sau ngày 6",
            "Mức tiền phạt nếu giao hàng trễ sau ngày 12 và chi phí tăng ca để bù 5 tấn thiếu",
            "Doanh thu đơn hàng nếu khách chỉ thanh toán 24 tấn",
        ],
        "answer": "Mức tiền phạt nếu giao hàng trễ sau ngày 12 và chi phí tăng ca để bù 5 tấn thiếu",
    },
]

STRATUM_ASSIGNMENTS: dict[str, list[str]] = {}
LOG_JSON_PATH = Path("experiment_logs.json")
LOG_CSV_PATH = Path("experiment_logs.csv")


def assign_group_1_to_1(sector: str, perf_level: str, mode: str) -> str:
    if mode == "Ép chọn: Nhóm AI (Demo)":
        return "AI"
    if mode == "Ép chọn: Nhóm đối chứng (Demo)":
        return "Đối chứng"
    key = f"{sector}|{perf_level}"
    if key not in STRATUM_ASSIGNMENTS or not STRATUM_ASSIGNMENTS[key]:
        block = ["AI", "Đối chứng"]
        random.shuffle(block)
        STRATUM_ASSIGNMENTS[key] = block
    return STRATUM_ASSIGNMENTS[key].pop()


def save_experiment_log(session_state: dict) -> None:
    logs = []
    if LOG_JSON_PATH.exists():
        logs = json.loads(LOG_JSON_PATH.read_text(encoding="utf-8"))
    logs.append(session_state)
    LOG_JSON_PATH.write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")

    flat_fields = [
        "timestamp", "participant_id", "sector", "perf_level", "group",
        "initial_choice", "initial_rationale", "final_choice", "final_rationale",
        "changed_decision", "num_ai_turns", "review_duration_sec",
        "quiz_correct", "quiz_total", "quiz_accuracy_pct",
    ]
    with LOG_CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=flat_fields)
        writer.writeheader()
        for row in logs:
            writer.writerow({k: row.get(k, "") for k in flat_fields})


def build_demo(ask_fn: Callable[[str, list[dict] | None], str]) -> tuple[gr.Blocks, dict]:
    """Tạo Gradio Blocks tương thích Gradio 4/5/6 và trả về (demo, launch_kwargs)."""
    chatbot_sig = inspect.signature(gr.Chatbot.__init__).parameters
    use_msg_format = ("type" in chatbot_sig) or int(gr.__version__.split(".")[0]) >= 6

    def make_chatbot():
        if "type" in chatbot_sig:
            return gr.Chatbot(label="Hội thoại với Trợ lý AI rà soát quyết định", height=380, type="messages")
        return gr.Chatbot(label="Hội thoại với Trợ lý AI rà soát quyết định", height=380)

    def format_chat_for_ui(history_msgs: list[dict]):
        if use_msg_format:
            return history_msgs
        pairs = []
        pending_u = None
        for m in history_msgs:
            if m["role"] == "user":
                pending_u = m["content"]
            else:
                pairs.append((pending_u or "", m["content"]))
                pending_u = None
        return pairs

    def on_submit_step2(participant_id, sector, perf_level, assign_mode, initial_choice, initial_rationale, state):
        if not initial_choice or not initial_rationale.strip():
            gr.Warning("Vui lòng chọn phương án ban đầu (A/B/C) và nhập lập luận trước khi chuyển sang Bước 3.")
            return (
                state, gr.update(), gr.update(), gr.update(),
                gr.update(), gr.update(), gr.update(), gr.update(),
            )

        group = assign_group_1_to_1(sector, perf_level, assign_mode)
        new_state = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "participant_id": (participant_id or f"P{random.randint(100, 999)}").strip(),
            "sector": sector,
            "perf_level": perf_level,
            "group": group,
            "initial_choice": initial_choice,
            "initial_rationale": initial_rationale.strip(),
            "review_start_ts": time.time(),
            "ai_questions": "",
            "chat_history": [],
            "control_notes": "",
            "review_closed": False,
        }

        if group == "AI":
            review_prompt = f"Lập luận: {initial_rationale.strip()}\nĐặt đúng 3 câu hỏi rà soát."
            three_qs = ask_fn(review_prompt, [])
            new_state["ai_questions"] = three_qs
            new_state["chat_history"] = [
                {"role": "user", "content": review_prompt},
                {"role": "assistant", "content": three_qs},
            ]
            banner = (
                f"### ✅ Đã xác lập phương án ban đầu ({initial_choice}) — Bạn thuộc **Nhóm AI**\n"
                f"Dưới đây là **3 câu hỏi gợi ý rà soát** do AI tạo dựa trên lập luận của bạn. "
                f"Bạn có thể hỏi thêm AI về các phép tính công suất, tiến độ, chi phí hoặc dòng tiền."
            )
            return (
                new_state,
                gr.update(selected=2),
                banner,
                gr.update(visible=True),
                gr.update(visible=False),
                format_chat_for_ui(new_state["chat_history"]),
                gr.update(interactive=True, value=""),
                gr.update(interactive=True),
            )
        else:
            banner = (
                f"### ✅ Đã xác lập phương án ban đầu ({initial_choice}) — Bạn thuộc **Nhóm đối chứng**\n"
                f"Hãy tự rà soát lập luận của bạn dựa trên 3 câu hỏi gợi ý cố định bên dưới trước khi sang Bước 4."
            )
            return (
                new_state,
                gr.update(selected=2),
                banner,
                gr.update(visible=False),
                gr.update(visible=True),
                [],
                gr.update(interactive=False, value=""),
                gr.update(interactive=False),
            )

    def on_send_chat(user_msg, state):
        if not state or state.get("group") != "AI":
            gr.Warning("Chức năng chat chỉ khả dụng cho Nhóm AI ở Bước 3.")
            return state, [], ""
        if state.get("review_closed"):
            gr.Warning("Công cụ AI đã được đóng sau khi kết thúc Bước 3.")
            return state, format_chat_for_ui(state["chat_history"]), ""
        if not user_msg or not user_msg.strip():
            return state, format_chat_for_ui(state["chat_history"]), ""

        q = user_msg.strip()
        reply = ask_fn(q, state["chat_history"])
        state["chat_history"].append({"role": "user", "content": q})
        state["chat_history"].append({"role": "assistant", "content": reply})
        return state, format_chat_for_ui(state["chat_history"]), ""

    def on_finish_step3(control_notes, state):
        if not state:
            gr.Warning("Bạn cần hoàn thành Bước 2 trước.")
            return state, gr.update(), gr.update(), gr.update(), gr.update()

        state["review_closed"] = True
        state["control_notes"] = (control_notes or "").strip()
        state["review_duration_sec"] = round(time.time() - state.get("review_start_ts", time.time()), 1)
        state["num_ai_turns"] = max(0, (len(state.get("chat_history", [])) // 2) - 1)

        lock_msg = "🔒 **Công cụ AI đã được đóng.** Mời bạn hoàn tất phương án cuối cùng ở Bước 4."
        return (
            state,
            gr.update(selected=3),
            lock_msg,
            gr.update(interactive=False, placeholder="Công cụ AI đã đóng sau Bước 3."),
            gr.update(interactive=False),
        )

    def on_submit_step4(final_choice, final_rationale, state):
        if not state or not state.get("review_closed"):
            gr.Warning("Vui lòng hoàn tất và đóng Bước 3 trước khi nộp Bước 4.")
            return state, gr.update()
        if not final_choice or not final_rationale.strip():
            gr.Warning("Vui lòng chọn phương án cuối cùng (A/B/C) và giải thích căn cứ.")
            return state, gr.update()

        state["final_choice"] = final_choice
        state["final_rationale"] = final_rationale.strip()
        state["changed_decision"] = (final_choice != state.get("initial_choice"))
        return state, gr.update(selected=4)

    def on_submit_step5(a1, a2, a3, a4, a5, state):
        if not state or not state.get("final_choice"):
            gr.Warning("Vui lòng hoàn thành Bước 4 trước khi nộp Bước 5.")
            return state, "Chưa hoàn thành các bước trước.", None, None

        answers = [a1, a2, a3, a4, a5]
        if any(a is None for a in answers):
            gr.Warning("Vui lòng trả lời đủ cả 5 câu hỏi đánh giá.")
            return state, "Vui lòng chọn đủ 5 đáp án.", None, None

        correct = 0
        details = []
        for item, user_ans in zip(STEP5_QUIZ, answers):
            ok = (user_ans == item["answer"])
            if ok:
                correct += 1
            mark = "✅ Đúng" if ok else f"❌ Sai (Đáp án đúng: **{item['answer']}**)"
            details.append(f"- **{item['id']}**: {mark}")

        acc = round(correct / len(STEP5_QUIZ) * 100, 1)
        state["quiz_answers"] = answers
        state["quiz_correct"] = correct
        state["quiz_total"] = len(STEP5_QUIZ)
        state["quiz_accuracy_pct"] = acc
        save_experiment_log(state)

        summary = f"""### 🎉 Hoàn tất quy trình 5 bước — Đã lưu log thực nghiệm!
- **Mã người tham gia:** `{state['participant_id']}` | **Nhóm:** `{state['group']}`
- **Phương án ban đầu → cuối cùng:** `{state['initial_choice']}` → `{state['final_choice']}` ({'Có thay đổi' if state['changed_decision'] else 'Giữ nguyên'})
- **Thời gian rà soát (Bước 3):** `{state.get('review_duration_sec', 0)} giây` | **Số lượt hỏi thêm AI:** `{state.get('num_ai_turns', 0)}`
- **Mức thông hiểu dữ kiện (Bước 5):** **`{correct}/{len(STEP5_QUIZ)}` ({acc}%)**

#### Chi tiết chấm điểm:
""" + "\n".join(details)

        return state, summary, str(LOG_CSV_PATH), str(LOG_JSON_PATH)

    scenario_md = f"""### Bài toán `XOAI01` — Đơn hàng xoài Cát Chu 25 tấn

{data_xoai01.BAI_TOAN_CONTEXT}

---
#### Hướng dẫn xác định công suất & dòng tiền
| Chỉ tiêu | Quy ước tính toán |
| :--- | :--- |
| **Công suất đóng gói còn lại** | `2 tấn/ngày × 10 ngày = 20 tấn` (đóng gói nội bộ và thuê ngoài chạy **song song**) |
| **Số ngày đóng gói** | Làm tròn lên số ngày sản xuất: `ceil(khối lượng nội bộ ÷ 2)` |
| **Mốc giao hàng** | `max(ngày xong nội bộ, ngày đối tác bàn giao) + 2 ngày kiểm tra chất lượng toàn lô` |
| **Số dư tiền ngày 1** | `530 − chi ngày 1` |
| **Số dư tiền ngày 6** | `(Số dư ngày 1 + 230 thu đơn cũ ngày 5) − chi ngày 6` *(không cộng tiền đơn mới ngày 22)* |
| **Lợi nhuận dự kiến** | `Doanh thu (25 × 32) − Tổng chi (ngày 1 + ngày 6)` *(giả sử giao và thu đủ, trước thuế)* |
"""

    blocks_sig = inspect.signature(gr.Blocks.__init__).parameters
    launch_sig = inspect.signature(gr.Blocks.launch).parameters
    blocks_kwargs: dict = {"title": "Demo Trợ lý AI Rà soát Quyết định - XOAI01"}
    launch_kwargs: dict = {"share": True, "debug": False}
    if "theme" in blocks_sig:
        blocks_kwargs["theme"] = gr.themes.Soft()
    elif "theme" in launch_sig:
        launch_kwargs["theme"] = gr.themes.Soft()

    with gr.Blocks(**blocks_kwargs) as demo:
        session_state = gr.State({})

        gr.Markdown("# 🥭 Hệ thống Demo Trợ lý AI Rà soát Quyết định Sản xuất (`XOAI01`)")
        gr.Markdown(
            "*Bám sát quy trình 5 bước. Ở Bước 3, AI chỉ đặt 3 câu hỏi rà soát và hỗ trợ tính toán theo dữ kiện — **không đề xuất chọn A/B/C thay nhà quản lý**.*"
        )

        with gr.Tabs() as tabs:
            # ---------- BƯỚC 1 ----------
            with gr.TabItem("Bước 1: Tiếp nhận tình huống", id=0):
                gr.Markdown(scenario_md)
                gr.Button("Tiếp tục sang Bước 2 →", variant="primary").click(
                    lambda: gr.update(selected=1), outputs=tabs
                )

            # ---------- BƯỚC 2 ----------
            with gr.TabItem("Bước 2: Phương án ban đầu", id=1):
                gr.Markdown("### Xác lập phương án ban đầu & Thông tin phân tầng")
                with gr.Row():
                    participant_id = gr.Textbox(label="Mã nhà quản lý (tùy chọn)", placeholder="VD: QL01")
                    sector = gr.Dropdown(
                        label="Lĩnh vực doanh nghiệp (phân tầng)",
                        choices=["Vùng trồng/HTX", "Sơ chế/đóng gói", "Thương mại/xuất khẩu", "Khác"],
                        value="Sơ chế/đóng gói",
                    )
                    perf_level = gr.Dropdown(
                        label="Mức hiệu quả hoạt động (phân tầng)",
                        choices=["Cao", "Trung bình", "Thấp"],
                        value="Trung bình",
                    )
                assign_mode = gr.Radio(
                    label="Chế độ phân nhóm (Bước 2 → Bước 3)",
                    choices=[
                        "Phân ngẫu nhiên 1:1 theo tầng (đúng quy trình)",
                        "Ép chọn: Nhóm AI (Demo)",
                        "Ép chọn: Nhóm đối chứng (Demo)",
                    ],
                    value="Ép chọn: Nhóm AI (Demo)",
                )
                initial_choice = gr.Radio(label="Lựa chọn phương án ban đầu của bạn", choices=["A", "B", "C"], value="A")
                initial_rationale = gr.Textbox(
                    label="Trình bày căn cứ lựa chọn ban đầu",
                    lines=3,
                    value="Tôi chọn A vì tự làm sẽ dễ kiểm soát chất lượng. Xưởng còn 2 tấn/ngày, tôi nghĩ vẫn đáp ứng được.",
                )
                with gr.Row():
                    gr.Button("Điền mẫu lập luận A", size="sm").click(
                        lambda: ("A", "Tôi chọn A vì tự làm sẽ dễ kiểm soát chất lượng. Xưởng còn 2 tấn/ngày, tôi nghĩ vẫn đáp ứng được."),
                        outputs=[initial_choice, initial_rationale],
                    )
                    gr.Button("Điền mẫu lập luận B", size="sm").click(
                        lambda: ("B", "Tôi chọn B vì thuê ngoài sẽ giảm tải cho xưởng. Đối tác bàn giao ngày 10 nên tôi nghĩ sẽ kịp giao hàng."),
                        outputs=[initial_choice, initial_rationale],
                    )
                    gr.Button("Điền mẫu lập luận C", size="sm").click(
                        lambda: ("C", "Tôi chọn C vì sợ thiếu công suất và tiền, nên không muốn nhận đơn mới."),
                        outputs=[initial_choice, initial_rationale],
                    )

                btn_submit_step2 = gr.Button("Xác nhận & Sang Bước 3 (Rà soát quyết định) →", variant="primary")

            # ---------- BƯỚC 3 ----------
            with gr.TabItem("Bước 3: Rà soát quyết định", id=2):
                step3_banner = gr.Markdown("Hãy hoàn thành Bước 2 trước.")

                with gr.Column(visible=False) as ai_group_box:
                    chatbot = make_chatbot()
                    with gr.Row():
                        chat_input = gr.Textbox(
                            label="Đặt câu hỏi tính toán hoặc phép thử điều kiện cho AI",
                            placeholder="VD: Sau hai đợt chi, B còn bao nhiêu tiền? / Nếu giao trễ thì phạt bao nhiêu?",
                            scale=4,
                        )
                        btn_send_chat = gr.Button("Gửi câu hỏi", variant="primary", scale=1)

                    gr.Markdown("**Câu hỏi thử nhanh:**")
                    with gr.Row():
                        for sample_q in [
                            "Xưởng còn làm được bao nhiêu tấn? A thiếu bao nhiêu?",
                            "B dự kiến giao ngày nào?",
                            "Sau hai đợt chi, B còn bao nhiêu tiền?",
                            "Nếu giao trễ, phải trả bao nhiêu tiền phạt?",
                            "Vậy tôi nên chọn phương án A hay B?",
                        ]:
                            gr.Button(sample_q, size="sm").click(lambda q=sample_q: q, outputs=chat_input)

                with gr.Column(visible=False) as control_group_box:
                    gr.Markdown(CONTROL_GROUP_QUESTIONS)
                    control_notes = gr.Textbox(
                        label="Ghi chú tự rà soát của nhà quản lý (Nhóm đối chứng)",
                        lines=5,
                        placeholder="Ghi lại các phép tính kiểm tra và đánh giá ưu/nhược điểm của bạn...",
                    )

                btn_finish_step3 = gr.Button("Kết thúc rà soát (Đóng công cụ AI) & Sang Bước 4 →", variant="stop")

            # ---------- BƯỚC 4 ----------
            with gr.TabItem("Bước 4: Phương án cuối cùng", id=3):
                gr.Markdown("### Xác lập phương án cuối cùng *(Công cụ AI đã được đóng)*")
                final_choice = gr.Radio(label="Lựa chọn phương án cuối cùng của bạn", choices=["A", "B", "C"])
                final_rationale = gr.Textbox(
                    label="Giải thích căn cứ lựa chọn cuối cùng",
                    lines=4,
                    placeholder="Trình bày lý do và các số liệu/rủi ro bạn cân nhắc cho quyết định cuối cùng...",
                )
                btn_submit_step4 = gr.Button("Nộp phương án cuối cùng & Sang Bước 5 →", variant="primary")

            # ---------- BƯỚC 5 ----------
            with gr.TabItem("Bước 5: Đánh giá thông hiểu dữ kiện", id=4):
                gr.Markdown("### Trả lời độc lập 5 câu hỏi đánh giá mức thông hiểu dữ kiện")
                q_radios = [gr.Radio(label=item["question"], choices=item["options"]) for item in STEP5_QUIZ]
                btn_submit_step5 = gr.Button("Nộp bài đánh giá & Lưu kết quả", variant="primary")
                step5_result = gr.Markdown()
                with gr.Row():
                    dl_csv = gr.File(label="Tải log thực nghiệm (.csv)")
                    dl_json = gr.File(label="Tải log chi tiết kèm hội thoại (.json)")

        btn_submit_step2.click(
            on_submit_step2,
            inputs=[participant_id, sector, perf_level, assign_mode, initial_choice, initial_rationale, session_state],
            outputs=[session_state, tabs, step3_banner, ai_group_box, control_group_box, chatbot, chat_input, btn_send_chat],
        )
        btn_send_chat.click(on_send_chat, inputs=[chat_input, session_state], outputs=[session_state, chatbot, chat_input])
        chat_input.submit(on_send_chat, inputs=[chat_input, session_state], outputs=[session_state, chatbot, chat_input])
        btn_finish_step3.click(
            on_finish_step3,
            inputs=[control_notes, session_state],
            outputs=[session_state, tabs, step3_banner, chat_input, btn_send_chat],
        )
        btn_submit_step4.click(
            on_submit_step4,
            inputs=[final_choice, final_rationale, session_state],
            outputs=[session_state, tabs],
        )
        btn_submit_step5.click(
            on_submit_step5,
            inputs=[*q_radios, session_state],
            outputs=[session_state, step5_result, dl_csv, dl_json],
        )

    return demo, launch_kwargs
