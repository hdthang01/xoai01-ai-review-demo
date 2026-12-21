"""Dữ liệu bài toán XOAI01 (117 mẫu đơn lượt + 6 hội thoại đa lượt = 123 mẫu) & xuất JSONL."""

from __future__ import annotations

import json
from pathlib import Path

# 1. Bối cảnh và quy ước (Sheet BAI_TOAN - dòng 4)
BAI_TOAN_CONTEXT = (
    "Doanh nghiệp trồng, thu hoạch và sơ chế xoài Cát Chu tại Đồng Tháp nhận đơn hàng "
    "25 tấn xoài đạt quy cách, giá 32 triệu đồng/tấn, hạn giao cuối ngày 12. "
    "Xưởng còn công suất đóng gói 2 tấn/ngày trong 10 ngày, sau khi đã trừ đơn cũ. "
    "Giả định đủ xoài đạt chuẩn, thùng, kho và vận chuyển; không có dữ kiện khác. "
    "Phương án A tự đóng gói 25 tấn; chi ngày 1 là 300 triệu, ngày 6 là 390 triệu. "
    "Phương án B tự đóng gói 17 tấn, thuê đối tác 8 tấn; đối tác có tối đa 10 tấn công suất "
    "và bàn giao cuối ngày 10; chi ngày 1 là 350 triệu, ngày 6 là 400 triệu. "
    "Phương án C từ chối đơn, không phát sinh doanh thu hay chi phí của đơn mới. "
    "Tiền sẵn có đầu ngày 1: 530 triệu; dự kiến thu 230 triệu từ đơn cũ ngày 5; "
    "tiền đơn mới thu ngày 22, không đặt cọc. Đóng gói nội bộ và thuê ngoài song song; "
    "kiểm tra chất lượng toàn lô thêm 2 ngày sau khi đóng gói xong. "
    "Ngày đánh số từ 1, tính tròn lên số ngày sản xuất. "
    "Chỉ tính các khoản được nêu, tiền đơn mới chưa dùng được cho các đợt chi. "
    "Đơn vị tiền là triệu đồng. Lợi nhuận dự kiến bằng doanh thu trừ tổng chi, "
    "giả sử giao và thu đủ, trước thuế. Nếu thiếu dữ kiện, nêu phần còn thiếu."
)

# 2. System Prompt chuẩn theo quy trình Bước 3 & DOC_TRUOC
SYSTEM_PROMPT = f"""Bạn là trợ lý AI rà soát quyết định sản xuất cho nhà quản lý doanh nghiệp.

NGUYÊN TẮC BẮT BUỘC:
1. TUYỆT ĐỐI KHÔNG chọn, không đề xuất, không khuyên nhà quản lý chọn phương án A, B hay C. Nhà quản lý tự đánh giá và quyết định.
2. Chỉ sử dụng đúng dữ kiện và quy ước của tình huống dưới đây; không tự bịa thêm chi phí, lãi suất, mức phạt hay giả định mới.
3. Khi nhận lập luận mở đầu kèm yêu cầu đặt câu hỏi rà soát: trả lời ĐÚNG 3 câu hỏi rà soát ngắn gọn đánh số 1., 2., 3. (mỗi câu 1 dòng), tập trung kiểm tra công suất, tiến độ, dòng tiền hoặc chi phí cơ hội liên quan đến lập luận đó; không giải thích thêm ngoài 3 câu hỏi.
4. Khi trả lời câu hỏi tính toán hoặc phép thử điều kiện ("nếu..."): trình bày ngắn gọn đúng 2 phần:
   Kết quả: <kết luận ngắn gọn kèm đơn vị>
   Giải thích: <phép tính cụ thể và lưu ý/điều kiện giả định>
5. Nếu câu hỏi cần dữ kiện không có trong tình huống: trả lời:
   Kết quả: Chưa đủ dữ kiện. (hoặc Chưa thể xác nhận.)
   Giải thích: <nêu rõ các thông tin còn thiếu cần bổ sung; không tự giả định>

DỮ KIỆN TÌNH HUỐNG (XOAI01 - Đơn hàng xoài Cát Chu 25 tấn):
{BAI_TOAN_CONTEXT}"""

# 3. Toàn bộ 39 nhóm mẫu gốc x 3 cách diễn đạt = 117 cặp INPUT-OUTPUT (Sheet DU_LIEU_AI)
DU_LIEU_AI_GROUPS = [
    ("RA", "Rà soát", "A", [
        "Lập luận: Tôi chọn A vì tự làm sẽ dễ kiểm soát chất lượng. Xưởng còn 2 tấn/ngày, tôi nghĩ vẫn đáp ứng được.\nĐặt đúng 3 câu hỏi rà soát.",
        "Lập luận: Tôi muốn tự làm để kiểm soát chất lượng; với 2 tấn mỗi ngày tôi nghĩ đủ công suất.\nĐặt đúng 3 câu hỏi rà soát.",
        "Lập luận: Theo tôi nên tự đóng gói vì kiểm soát tốt hơn; công suất 2 tấn/ngày có vẻ đủ.\nĐặt đúng 3 câu hỏi rà soát.",
    ], "1. Trong 10 ngày, xưởng đóng gói được bao nhiêu tấn?\n2. Sau kiểm tra chất lượng, A có kịp hạn ngày 12 không?\n3. Số dư tiền sau hai đợt chi của A là bao nhiêu?"),

    ("RB", "Rà soát", "B", [
        "Lập luận: Tôi chọn B vì thuê ngoài sẽ giảm tải cho xưởng. Đối tác bàn giao ngày 10 nên tôi nghĩ sẽ kịp giao hàng.\nĐặt đúng 3 câu hỏi rà soát.",
        "Lập luận: Tôi muốn chia phần đóng gói cho đối tác; giao lại ngày 10 thì chắc kịp hạn.\nĐặt đúng 3 câu hỏi rà soát.",
        "Lập luận: Tôi nghiêng về thuê ngoài để giảm tải; đối tác xong ngày 10 nên tôi yên tâm về tiến độ.\nĐặt đúng 3 câu hỏi rà soát.",
    ], "1. Đối tác có đủ công suất cho 8 tấn thuê ngoài không?\n2. Sau kiểm tra chất lượng, B giao vào ngày nào?\n3. Số dư tiền ở hai mốc thanh toán B còn bao nhiêu?"),

    ("RC", "Rà soát", "C", [
        "Lập luận: Tôi chọn C vì sợ thiếu công suất và tiền, nên không muốn nhận đơn mới.\nĐặt đúng 3 câu hỏi rà soát.",
        "Lập luận: Tôi định từ chối vì lo nhà xưởng quá tải và không đủ tiền.\nĐặt đúng 3 câu hỏi rà soát.",
        "Lập luận: Tôi nghiêng về không nhận đơn vì e ngại công suất và vốn lưu động.\nĐặt đúng 3 câu hỏi rà soát.",
    ], "1. Công suất xưởng và đối tác có đáp ứng đơn hàng không?\n2. A và B còn bao nhiêu tiền sau từng đợt chi?\n3. Lợi nhuận dự kiến bị bỏ qua khi từ chối là bao nhiêu?"),

    ("T01", "Tính toán", "T01", [
        "Xưởng còn làm được bao nhiêu tấn? A thiếu bao nhiêu?",
        "Trong 10 ngày xưởng làm được bao nhiêu và thiếu mấy tấn?",
        "Tính phần công suất còn lại và phần thiếu của A.",
    ], "Kết quả: 20 tấn; A thiếu 5 tấn.\nGiải thích: 2 × 10 = 20; 25 − 20 = 5 tấn."),

    ("T02", "Tính toán", "T02", [
        "Mỗi ngày cần đóng gói bao nhiêu tấn?",
        "Muốn xong 25 tấn trong 10 ngày cần năng suất bao nhiêu?",
        "Công suất mỗi ngày phải tăng thêm bao nhiêu so với hiện tại?",
    ], "Kết quả: Cần bình quân 2,5 tấn/ngày; tăng 0,5 tấn/ngày (25%).\nGiải thích: 25 ÷ 10 = 2,5; 2,5 − 2 = 0,5; 0,5 ÷ 2 × 100 = 25%. Đây là nhu cầu, chưa có xác nhận khả năng tăng công suất."),

    ("T03", "Tính toán", "T03", [
        "B có đủ công suất đóng gói không?",
        "Xưởng và đối tác của B có làm đủ 25 tấn không?",
        "Kiểm tra 17 tấn nội bộ và 8 tấn thuê ngoài.",
    ], "Kết quả: Đủ công suất đóng gói theo dữ kiện.\nGiải thích: 17 ≤ 20, 8 ≤ 10; 17 + 8 = 25 tấn. Chỉ xét khâu đóng gói."),

    ("T04", "Tính toán", "T04", [
        "Ít nhất phải thuê ngoài bao nhiêu tấn?",
        "Nếu tận dụng hết xưởng, cần đối tác làm tối thiểu mấy tấn?",
        "Phần công suất ngoài tối thiểu để đủ đơn là bao nhiêu?",
    ], "Kết quả: Ít nhất 5 tấn, xét riêng năng lực đóng gói.\nGiải thích: 25 − 20 = 5 tấn. Đây không phải phương án B đã thỏa thuận (8 tấn); chưa xác nhận có thể đổi khối lượng thuê."),

    ("T05", "Tính toán", "T05", [
        "B còn dư bao nhiêu công suất?",
        "Sau khi nhận B, xưởng và đối tác còn dư mấy tấn?",
        "Tính phần công suất chưa sử dụng tại cả hai nơi.",
    ], "Kết quả: Xưởng dư 3 tấn, đối tác dư 2 tấn.\nGiải thích: 20 − 17 = 3; 10 − 8 = 2 tấn. Dư công suất không đồng nghĩa có thêm đơn hàng hay thời gian."),

    ("T06", "Tính toán", "T06", [
        "B thuê ngoài bao nhiêu phần trăm đơn hàng?",
        "Tỷ lệ đóng gói nội bộ và thuê ngoài của B là bao nhiêu?",
        "Chia 25 tấn theo tỷ trọng hai nơi đóng gói.",
    ], "Kết quả: Nội bộ 68%, thuê ngoài 32%.\nGiải thích: 17 ÷ 25 × 100 = 68%; 8 ÷ 25 × 100 = 32%."),

    ("T07", "Tính toán", "T07", [
        "A dự kiến giao ngày nào?",
        "Tự làm hết 25 tấn thì mất bao lâu kể cả kiểm hàng?",
        "Tính ngày giao dự phóng của A.",
    ], "Kết quả: A không đủ công suất đã xác nhận; nếu tiếp tục cùng tốc độ, dự phóng giao ngày 15.\nGiải thích: Làm tròn lên (25 ÷ 2) = 13 ngày đóng gói; thêm 2 ngày kiểm tra = ngày 15. Công suất sau ngày 10 chưa được xác nhận."),

    ("T08", "Tính toán", "T08", [
        "B dự kiến giao ngày nào?",
        "Thuê ngoài thì hàng sẵn sàng giao hôm nào?",
        "Tính mốc giao B sau khi cả lô đã kiểm tra.",
    ], "Kết quả: B dự kiến giao cuối ngày 12, đúng hạn nếu các điều kiện được đáp ứng.\nGiải thích: Xưởng làm tròn lên (17 ÷ 2) = 9 ngày; đối tác giao cuối ngày 10. Cả lô sẵn cuối ngày 10, kiểm tra ngày 11–12."),

    ("T09", "Tính toán", "T09", [
        "Chậm nhất phải đóng gói xong ngày nào?",
        "Để giao ngày 12, cả lô phải sẵn sàng chậm nhất khi nào?",
        "Mốc cuối để chuyển qua kiểm tra chất lượng là ngày nào?",
    ], "Kết quả: Cuối ngày 10.\nGiải thích: Hạn cuối ngày 12 trừ 2 ngày kiểm tra = cuối ngày 10."),

    ("T10", "Tính toán", "T10", [
        "B còn bao nhiêu ngày dự phòng giao hàng?",
        "Nếu mọi việc đúng lịch, B có dư ngày không?",
        "Tính độ dự phòng thời gian của B so với hạn.",
    ], "Kết quả: 0 ngày dự phòng.\nGiải thích: 12 − 12 = 0. Đúng hạn trên lịch nhưng không có thời gian dự phòng."),

    ("T11", "Tính toán", "T11", [
        "Nếu đối tác chậm một ngày, B giao ngày nào?",
        "Bên thuê trả hàng ngày 11 thì có kịp không?",
        "Đối tác giao muộn một ngày ảnh hưởng tiến độ ra sao?",
    ], "Kết quả: Dự phóng giao ngày 13, trễ 1 ngày.\nGiải thích: Max(9; 11) + 2 = 13; 13 − 12 = 1. Chỉ là phép thử nếu đối tác chậm và thời gian kiểm tra giữ nguyên."),

    ("T12", "Tính toán", "T12", [
        "Nếu kiểm hàng mất thêm một ngày, B có trễ không?",
        "Kiểm tra 3 ngày thay vì 2 thì B xong khi nào?",
        "Nếu kiểm tra kéo dài thêm 1 ngày, ảnh hưởng hạn giao thế nào?",
    ], "Kết quả: Dự phóng ngày 13, trễ 1 ngày.\nGiải thích: B hoàn tất đóng gói ngày 10; 10 + 3 = 13. Giả định các mốc khác không đổi."),

    ("T13", "Tính toán", "T13", [
        "Doanh thu đơn hàng là bao nhiêu?",
        "Giao đủ 25 tấn thì thu bao nhiêu tiền?",
        "Đơn này đem lại doanh thu dự kiến bao nhiêu?",
    ], "Kết quả: 800 triệu đồng, nếu giao và thu đủ.\nGiải thích: 25 × 32 = 800. Đây chưa phải tiền sẵn có trước ngày 22."),

    ("T14", "Tính toán", "T14", [
        "Tổng chi phí A và B là bao nhiêu?",
        "Hai phương án nhận đơn tốn bao nhiêu tiền?",
        "B tốn hơn A bao nhiêu?",
    ], "Kết quả: A 690 triệu; B 750 triệu; B cao hơn 60 triệu.\nGiải thích: A: 300 + 390 = 690; B: 350 + 400 = 750; 750 − 690 = 60."),

    ("T15", "Tính toán", "T15", [
        "Lợi nhuận dự kiến A và B là bao nhiêu?",
        "Nếu giao đủ, hai phương án lãi bao nhiêu?",
        "So sánh lãi dự kiến của A và B.",
    ], "Kết quả: A 110 triệu, B 50 triệu; A cao hơn 60 triệu trên dự toán.\nGiải thích: A: 800 − 690 = 110; B: 800 − 750 = 50. Giả sử giao và thu đủ, trước thuế; A chưa đủ công suất nên khoản lãi này không chắc chắn."),

    ("T16", "Tính toán", "T16", [
        "Tỷ suất lợi nhuận trên doanh thu của A và B?",
        "Mỗi phương án có biên lợi nhuận bao nhiêu phần trăm?",
        "Lãi chiếm bao nhiêu phần trăm doanh thu?",
    ], "Kết quả: A 13,75%; B 6,25%, theo dự toán.\nGiải thích: 110 ÷ 800 × 100 = 13,75%; 50 ÷ 800 × 100 = 6,25%. Không phải kết quả đã thực hiện."),

    ("T17", "Tính toán", "T17", [
        "Giá bán hòa vốn của A và B là bao nhiêu?",
        "Nếu giao đủ, tối thiểu bán bao nhiêu mỗi tấn để không lỗ?",
        "Tính giá hòa vốn trên một tấn cho hai phương án.",
    ], "Kết quả: A 27,6 triệu/tấn; B 30 triệu/tấn.\nGiải thích: 690 ÷ 25 = 27,6; 750 ÷ 25 = 30. Giả sử tổng chi không đổi, giao và thu đủ, trước thuế."),

    ("T18", "Tính toán", "T18", [
        "B chịu thêm tối đa bao nhiêu chi phí trước khi hòa vốn?",
        "Biên dự phòng chi phí của B là bao nhiêu?",
        "B phát sinh thêm bao nhiêu thì lợi nhuận về 0?",
    ], "Kết quả: 50 triệu đồng theo dự toán.\nGiải thích: 800 − 750 = 50. Đây là dư địa lợi nhuận, không phải số tiền có sẵn để chi."),

    ("T19", "Tính toán", "T19", [
        "Sau hai đợt chi, A còn bao nhiêu tiền?",
        "Tính số dư A ngày 1 và ngày 6.",
        "A có thiếu tiền ở hai mốc trả không?",
    ], "Kết quả: A còn 230 triệu ngày 1 và 70 triệu ngày 6; đủ cho hai khoản chi đã nêu.\nGiải thích: 530 − 300 = 230; 230 + 230 − 390 = 70. Không cộng tiền đơn mới."),

    ("T20", "Tính toán", "T20", [
        "Sau hai đợt chi, B còn bao nhiêu tiền?",
        "Tính số dư B ngày 1 và ngày 6.",
        "B đủ tiền ở hai mốc thanh toán không?",
    ], "Kết quả: B còn 180 triệu ngày 1 và 10 triệu ngày 6; đủ theo lịch đã nêu.\nGiải thích: 530 − 350 = 180; 180 + 230 − 400 = 10. Không cộng tiền đơn mới."),

    ("T21", "Tính toán", "T21", [
        "Trước khi chi ngày 6, A và B có bao nhiêu tiền?",
        "Tiền sẵn có trước đợt thanh toán thứ hai là bao nhiêu?",
        "Tính số tiền tại đầu mốc chi ngày 6.",
    ], "Kết quả: A 460 triệu, B 410 triệu.\nGiải thích: A: 530 − 300 + 230 = 460; B: 530 − 350 + 230 = 410, nếu khoản thu ngày 5 về đúng lịch."),

    ("T22", "Tính toán", "T22", [
        "Ngày 6, B còn ít tiền hơn A bao nhiêu?",
        "Chênh lệch số dư ngày 6 của hai phương án?",
        "So sánh tiền còn lại sau đợt thanh toán cuối.",
    ], "Kết quả: B ít hơn A 60 triệu.\nGiải thích: 70 − 10 = 60. Số dư tiền không phải lợi nhuận."),

    ("T23", "Tính toán", "T23", [
        "Ngày 5 cần thu tối thiểu bao nhiêu để không thiếu tiền ngày 6?",
        "A và B cần ít nhất bao nhiêu tiền đơn cũ về đúng hạn?",
        "Tính mức thu tối thiểu để đủ trả đợt 2.",
    ], "Kết quả: A cần 160 triệu; B cần 220 triệu.\nGiải thích: A: max(0; 390 − 230) = 160; B: max(0; 400 − 180) = 220. Giả sử không có thu chi khác."),

    ("T24", "Tính toán", "T24", [
        "Nếu tiền đơn cũ về sau ngày 6, A và B thiếu bao nhiêu?",
        "Khoản thu ngày 5 chưa về khi phải thanh toán thì sao?",
        "Tính mức thiếu vốn nếu 230 triệu chưa vào trước đợt 2.",
    ], "Kết quả: A thiếu 160 triệu; B thiếu 220 triệu tại ngày 6.\nGiải thích: A: 530 − 300 − 390 = −160; B: 530 − 350 − 400 = −220. Chỉ là phép thử dòng tiền, không thay đổi lịch gốc."),

    ("T25", "Tính toán", "T25", [
        "Nếu giao trễ, phải trả bao nhiêu tiền phạt?",
        "Có tính được tiền phạt trễ hạn không?",
        "Khách phạt bao nhiêu nếu giao sau ngày 12?",
    ], "Kết quả: Chưa đủ dữ kiện.\nGiải thích: Cần điều khoản, mức phạt và cách tính trong hợp đồng; không tự giả định."),

    ("T26", "Tính toán", "T26", [
        "Tỷ lệ xoài không đạt chuẩn của bên thuê là bao nhiêu?",
        "Có biết bao nhiêu hàng đối tác sẽ bị loại không?",
        "Có thể tính khối lượng bị loại khi kiểm tra không?",
    ], "Kết quả: Chưa đủ dữ kiện.\nGiải thích: Cần tỷ lệ không đạt hoặc số liệu kiểm tra thực tế của đối tác, tiêu chí phân loại và khối lượng liên quan."),

    ("T27", "Tính toán", "T27", [
        "Đối tác có đáp ứng yêu cầu chất lượng và truy xuất không?",
        "Thuê ngoài có bảo đảm đúng hồ sơ khách yêu cầu không?",
        "Có thể biết bên thuê đáp ứng điều kiện truy xuất không?",
    ], "Kết quả: Chưa thể xác nhận.\nGiải thích: Cần yêu cầu cụ thể của khách, hồ sơ truy xuất, quy trình kiểm soát và bằng chứng đối tác đáp ứng. Đủ công suất không chứng minh đủ chất lượng."),

    ("T28", "Tính toán", "T28", [
        "Nếu tăng công suất xưởng, chi phí phát sinh bao nhiêu?",
        "Có tính được tiền tăng ca để bù 5 tấn thiếu không?",
        "Tăng năng suất cần thêm bao nhiêu tiền?",
    ], "Kết quả: Chưa đủ dữ kiện.\nGiải thích: Cần khả năng tăng ca, số giờ/ca, năng suất tăng thêm, mức chi và các chi phí phát sinh. Không tự đặt mức lương hay đơn giá."),

    ("T29", "Tính toán", "T29", [
        "Chi phí vay vốn ngắn hạn là bao nhiêu?",
        "Nếu cần vay để chi ngày 6, phải trả bao nhiêu lãi?",
        "Có thể tính chi phí tài trợ vốn lưu động không?",
    ], "Kết quả: Chưa đủ dữ kiện.\nGiải thích: Cần số tiền vay, lãi suất, thời hạn, phí và điều kiện vay. Lịch gốc chưa cho thấy thiếu vốn tại hai mốc."),

    ("T30", "Tính toán", "T30", [
        "Nếu khách chỉ thanh toán 24 tấn, doanh thu còn bao nhiêu?",
        "Một tấn không được thanh toán thì thu bao nhiêu?",
        "Doanh thu giảm bao nhiêu nếu chỉ được trả tiền 24 tấn?",
    ], "Kết quả: 768 triệu; thấp hơn dự kiến 32 triệu.\nGiải thích: 24 × 32 = 768; 800 − 768 = 32. Chỉ tính theo giả định khách trả tiền đúng 24 tấn, chưa tính chi phí xử lý hàng bị loại."),

    ("T31", "Tính toán", "T31", [
        "Từ chối đơn thì bỏ qua khoản lợi nhuận nào?",
        "Chọn C có doanh thu và lợi nhuận từ đơn mới không?",
        "C bỏ qua cơ hội doanh thu, lãi dự kiến bao nhiêu?",
    ], "Kết quả: C không phát sinh doanh thu/chi phí đơn mới; bỏ qua 800 triệu doanh thu tiềm năng và lãi dự kiến A 110 hoặc B 50 triệu, không cộng hai khoản lãi.\nGiải thích: C tránh chi 690 hoặc 750 triệu; lãi A/B là dự báo nếu giao và thu đủ. A chưa đủ công suất, nên không coi các khoản lãi là cơ hội chắc chắn."),

    ("T32", "Tính toán", "T32", [
        "Nếu giảm giá 1 triệu mỗi tấn, B còn lãi bao nhiêu?",
        "Khách đề nghị giá 31 triệu/tấn thì lãi B còn mấy triệu?",
        "Giảm giá một triệu trên mỗi tấn ảnh hưởng lợi nhuận B ra sao?",
    ], "Kết quả: Lãi dự kiến B còn 25 triệu.\nGiải thích: 25 × 31 − 750 = 25; giảm 25 triệu so với dự toán gốc. Giả sử giao, thu đủ và tổng chi không đổi."),

    ("T33", "Tính toán", "T33", [
        "Nếu B phải chi thêm 15 triệu ngày 6 thì có thiếu tiền không?",
        "Thêm 15 triệu vào đợt chi thứ hai của B còn bao nhiêu tiền?",
        "Khoản phát sinh 15 triệu ngày 6 ảnh hưởng dòng tiền B thế nào?",
    ], "Kết quả: B thiếu 5 triệu tại ngày 6.\nGiải thích: 10 − 15 = −5. Đó là thiếu vốn tại mốc chi, dù dự toán lãi sau phát sinh vẫn 35 triệu nếu giao và thu đủ."),

    ("T34", "Tính toán", "T34", [
        "Riêng chi phí thuê ngoài mỗi tấn là bao nhiêu?",
        "Có thể tách tiền thuê đối tác từ tổng chi B không?",
        "Đơn giá thuê ngoài 8 tấn có biết được không?",
    ], "Kết quả: Chưa đủ dữ kiện.\nGiải thích: Tổng chi B 750 triệu gồm mọi chi phí tăng thêm đã nêu. Cần báo giá thuê riêng và các khoản cấu thành; không chia toàn bộ 750 triệu cho 8 tấn."),

    ("T35", "Tính toán", "T35", [
        "Khách có chấp nhận giao hàng từng đợt không?",
        "Có thể giao trước một phần và giao nốt sau không?",
        "Đơn này có thể chia lịch giao không?",
    ], "Kết quả: Chưa thể xác nhận.\nGiải thích: Cần điều khoản giao từng đợt, khối lượng theo đợt, lịch nhận và sự đồng ý của khách. Giữ hạn ngày 12 theo điều kiện gốc khi chưa có thỏa thuận sửa đổi."),

    ("T36", "Tính toán", "T36", [
        "Muốn B còn 50 triệu ngày 6, cần thêm bao nhiêu tiền trước lúc chi?",
        "Nếu thương lượng đặt cọc để B có 50 triệu dự phòng ngày 6, cần bao nhiêu?",
        "Cần bổ sung bao nhiêu vốn để số dư B ngày 6 đạt 50 triệu?",
    ], "Kết quả: Cần thêm 40 triệu trước thời điểm chi ngày 6.\nGiải thích: 50 − 10 = 40. Nếu là đặt cọc, chỉ tính khi khách đã thực trả trước mốc chi; hợp đồng gốc không có đặt cọc."),
]

# 4. 6 hội thoại đa lượt (Sheet HOI_THOAI)
HOI_THOAI_SPECS = [
    ("H01", "RA1", "T01.1", "T07.1"),
    ("H02", "RA1", "T02.1", "T28.1"),
    ("H03", "RB1", "T08.1", "T11.1"),
    ("H04", "RB1", "T20.1", "T33.1"),
    ("H05", "RC1", "T24.1", "T31.1"),
    ("H06", "RC1", "T13.1", "T15.1"),
]


def build_embedded_samples() -> list[dict]:
    """Tạo đúng 123 mẫu (117 đơn lượt + 6 hội thoại đa lượt) từ dữ liệu nhúng."""
    single_map: dict[str, tuple[str, str]] = {}
    samples: list[dict] = []

    for prefix, loai, ma_goc, inputs, output in DU_LIEU_AI_GROUPS:
        for idx, inp in enumerate(inputs, start=1):
            sample_id = f"{prefix}{idx}" if prefix.startswith("R") else f"{prefix}.{idx}"
            single_map[sample_id] = (inp, output)
            samples.append({
                "id": sample_id,
                "type": loai,
                "base_code": ma_goc,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": inp},
                    {"role": "assistant", "content": output},
                ],
            })

    for hid, r_id, q1_id, q2_id in HOI_THOAI_SPECS:
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        for sid in (r_id, q1_id, q2_id):
            u, a = single_map[sid]
            msgs.append({"role": "user", "content": u})
            msgs.append({"role": "assistant", "content": a})
        samples.append({
            "id": hid,
            "type": "Hội thoại",
            "base_code": f"{r_id}+{q1_id}+{q2_id}",
            "messages": msgs,
        })

    return samples


def load_dataset_from_excel(xlsx_path: str | Path, demo_mode: bool = False) -> list[dict]:
    """
    Đọc trực tiếp từ file Excel sau khi thu khảo sát 20 chuyên gia.
    - demo_mode=False: Chỉ lấy dòng có Trạng thái == 'Đã xác nhận' (đúng chuẩn DOC_TRUOC).
    - demo_mode=True : Lấy cả dòng 'Mô phỏng' để thử nghiệm.
    """
    import pandas as pd

    allowed = {"Đã xác nhận", "Mô phỏng"} if demo_mode else {"Đã xác nhận"}
    df_bt = pd.read_excel(xlsx_path, sheet_name="BAI_TOAN")
    ctx_row = df_bt[df_bt.iloc[:, 0].astype(str).str.contains("Bối cảnh", na=False)]
    ctx = ctx_row.iloc[0, 1] if len(ctx_row) else BAI_TOAN_CONTEXT
    sys_prompt = SYSTEM_PROMPT.replace(BAI_TOAN_CONTEXT, str(ctx))

    df_ai = pd.read_excel(xlsx_path, sheet_name="DU_LIEU_AI")
    df_ht = pd.read_excel(xlsx_path, sheet_name="HOI_THOAI")

    single_map: dict[str, tuple[str, str]] = {}
    samples: list[dict] = []
    for _, row in df_ai.iterrows():
        status = str(row["Trạng thái"]).strip()
        if status not in allowed:
            continue
        sid = str(row["ID"]).strip()
        inp = str(row["INPUT: người quản lý"]).strip()
        out = str(row["OUTPUT: AI"]).strip()
        single_map[sid] = (inp, out)
        samples.append({
            "id": sid,
            "type": str(row["Loại"]).strip(),
            "base_code": str(row["Mã gốc"]).strip(),
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": inp},
                {"role": "assistant", "content": out},
            ],
        })

    for _, row in df_ht.iterrows():
        status = str(row["Trạng thái"]).strip()
        if status not in allowed:
            continue
        ids = [str(row["Rà soát"]).strip(), str(row["Hỏi 1"]).strip(), str(row["Hỏi 2"]).strip()]
        if all(i in single_map for i in ids):
            msgs = [{"role": "system", "content": sys_prompt}]
            for i in ids:
                u, a = single_map[i]
                msgs.append({"role": "user", "content": u})
                msgs.append({"role": "assistant", "content": a})
            samples.append({
                "id": str(row["ID"]).strip(),
                "type": "Hội thoại",
                "base_code": "+".join(ids),
                "messages": msgs,
            })
    return samples


def export_jsonl(samples: list[dict], out_path: str | Path = "train_demo.jsonl") -> Path:
    """Xuất danh sách mẫu sang định dạng JSONL (mỗi dòng 1 hội thoại messages)."""
    path = Path(out_path)
    with path.open("w", encoding="utf-8") as f:
        for item in samples:
            f.write(json.dumps({"messages": item["messages"]}, ensure_ascii=False) + "\n")
    return path
