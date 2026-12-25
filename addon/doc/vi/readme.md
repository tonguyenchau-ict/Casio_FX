Casio Calculator – Máy tính Casio FX & Toán phổ thông
Tác giả: NDC Team
Phiên bản: 2027.1
Ngôn ngữ hỗ trợ: Song ngữ Tiếng Việt & Tiếng Anh (chế độ Tự động theo NVDA, Tiếng Việt hoặc English độc lập)
Tương thích NVDA: Từ 2026.1.0 trở lên (đã kiểm thử tới NVDA 2027.1.0)
1. Giới thiệu
Casio Calculator (casio_fx) là tiện ích bổ sung cho trình đọc màn hình NVDA, mô phỏng hệ thống phím lệnh MENU quen thuộc của máy tính khoa học Casio fx-580VN X, kết hợp bộ công cụ giải toán phổ thông từ số học, đại số, hình học đến giải tích và xác suất – thống kê.
• Song ngữ Việt – Anh độc lập & chuyển đổi tức thời: Toàn bộ giao diện hộp thoại, hệ thống phím lệnh, báo cáo HTML và bộ đọc công thức toán học đều hỗ trợ đầy đủ Tiếng Việt và Tiếng Anh. Người dùng có thể để tự động theo ngôn ngữ NVDA hoặc chọn cố định một ngôn ngữ riêng cho tiện ích và đổi nóng ngay khi đang làm việc.
• Đọc kết quả toán học thành lời tự nhiên có cấu trúc rõ ràng (theo ngôn ngữ đang chọn) hoặc chuyển nhanh sang ký hiệu chuẩn quốc tế.
• Hỗ trợ nhập/xuất LaTeX và MathML, duyệt công thức theo cây cấu trúc và tương tác trực tiếp bằng MathCAT.
• Hỗ trợ thanh ghi biến nhớ (Ans, A, B, C, D, M), chuyển đổi kết quả chính xác ↔ xấp xỉ thập phân (S↔D), đổi hệ góc Độ/Radian và lưu lịch sử phép tính.
• Cho phép tính nhanh hoặc nạp trực tiếp công thức đang bôi đen từ bất kỳ văn bản nào vào bảng tính LaTeX.
2. Cài đặt & Nạp thư viện toán học
1. Cài đặt gói .nvda-addon qua Add-on Store của NVDA hoặc mở trực tiếp tệp cài đặt, sau đó khởi động lại NVDA.
2. Trong lần khởi chạy đầu tiên, tiện ích sẽ kiểm tra hai thư viện tính toán ký hiệu mpmath và sympy (tổng dung lượng khoảng 12 MB).
3. Khi hộp thoại xác nhận xuất hiện, chọn Có (Yes) để tiện ích tự động tải gói chính thức từ kho PyPI (pypi.org), kiểm tra mã toàn vẹn SHA-256, giải nén vào thư mục lib/ của tiện ích và tự khởi động lại NVDA.
4. Bạn cũng có thể chủ động tải hoặc cài đặt lại thư viện bất cứ lúc nào trong Thiết lập NVDA → Casio Calculator hoặc nhấn I khi đang mở lớp phím lệnh Casio.
Lưu ý an toàn: Tiện ích tự động vô hiệu hóa trên màn hình bảo mật của Windows (UAC, màn hình đăng nhập) và không ghi tệp hoặc tải thư viện khi NVDA đang chạy ở chế độ bản sao tạm thời.
3. Phím tắt toàn cục trong NVDA
Phím tắt
Chức năng
NVDA+Shift+C
Mở Menu chính máy tính khoa học Casio FX (cũng có thể mở từ Trình đơn NVDA → Công cụ → Máy tính Casio FX...).
NVDA+Alt+C
Bật lớp phím lệnh Casio FX (gõ mã lệnh 0–9, A, H, dùng mũi tên đổi ngôn ngữ hoặc phím nhanh bên dưới; nhấn F1 để nghe gợi ý, Backspace lùi một cấp, Esc để thoát).
Phím nhanh ngay sau khi bấm NVDA+Alt+C
• Mũi tên Trái / Mũi tên Phải: Chuyển đổi nhanh ngôn ngữ hiển thị & đọc toán của tiện ích (Tiếng Việt ↔ English) mà không cần mở Thiết lập.
• M: Mở Menu chính Casio FX.
• L: Mở bảng tính LaTeX & MathML và tự nạp công thức đang bôi đen (nếu có).
• S: Tính hoặc giải nhanh biểu thức toán học đang bôi đen và đọc ngay kết quả.
• R: Đọc nhanh toàn bộ biến nhớ Ans, A, B, C, D và M.
• G: Chuyển đổi nhanh đơn vị góc giữa Độ (Degree) và Radian.
• I: Tải hoặc cài đặt lại thư viện toán học mpmath và sympy.
Ngoài ra, trong hộp thoại Cử chỉ nhập liệu (Input Gestures) của NVDA dưới nhóm Casio Calculator, bạn có thể tự gán phím tắt riêng cho các lệnh chưa gán sẵn: mở thẳng chế độ Tính biểu thức (MENU 1), mở bảng tính LaTeX từ vùng chọn, tính nhanh vùng chọn, đọc biến nhớ, đổi hệ góc, mở Lịch sử phép tính (MENU H) và cài đặt lại thư viện. Tên lệnh trong Cử chỉ nhập liệu và mục trình đơn Công cụ sẽ tự động cập nhật theo ngôn ngữ đang chọn của tiện ích.
4. Hệ thống phím lệnh MENU chuẩn Casio FX
Bạn có thể gõ trực tiếp các mã lệnh sau khi bật lớp phím NVDA+Alt+C hoặc nhấn F2 trong bất kỳ hộp thoại nào của tiện ích. Trong Menu chính, nhấn Ctrl+F để tìm nhanh chức năng theo từ khóa tiếng Việt (có dấu hoặc không dấu), tiếng Anh hoặc mã lệnh:
Mã lệnh
Chế độ / Chức năng
0
Tính toán bằng LaTeX & MathML (tính giá trị, rút gọn, giải phương trình thực theo x)
1
Tính giá trị biểu thức thông thường
2
Khảo sát Số phức toàn diện (phần thực, phần ảo, liên hợp, mô-đun, argument)
3-1
Phân tích thừa số nguyên tố
3-6
Hoán vị (n!), Chỉnh hợp (nPr) và Tổ hợp (nCr)
4-1
Đạo hàm cấp 1, cấp 2 và đạo hàm tại một điểm
4-2
Nguyên hàm và Tích phân xác định
4-6
Tính toán Lượng giác
5-1
Tính toán Vectơ trong không gian Oxyz
6-2
Thống kê & Hồi quy tuyến tính y = ax + b (kèm hệ số tương quan r)
7
Chuyên đề Toán phổ thông (26 dạng toán chia theo 5 nhóm: Số học & đo lường, Đại số & dãy số, Hình học, Thống kê & xác suất, Giải tích)
8
Lập bảng giá trị hàm số (TABLE, tối đa 45 dòng kèm tổng hợp Min/Max)
9-1-2 / 9-1-3 / 9-1-4
Giải hệ phương trình bậc nhất 2 ẩn, 3 ẩn và 4 ẩn
9-2-2 / 9-2-3 / 9-2-4
Giải phương trình đa thức bậc 2, bậc 3 và bậc 4
9-3
Tìm nghiệm phương trình bất kỳ (SOLVE)
A-0 / A-2-1..4 / A-3-1..4 / A-4-1..4
Giải bất phương trình đa thức bậc 2, bậc 3 và bậc 4 theo các chiều >, <, >=, <=
H
Lịch sử phép tính & Thanh ghi nhớ
5. Phím chức năng trong hộp thoại Casio
Phím
Tác dụng
F1
Đọc hướng dẫn phím tắt Casio (hoặc danh sách lệnh con khi đang ở chế độ MENU/STO).
F2
Kích hoạt chế độ nhập mã lệnh MENU ngay trong hộp thoại (nhấn F2 lần nữa hoặc M để về Menu chính; nhấn Mũi tên Trái/Phải ngay sau F2 để đổi nóng ngôn ngữ Tiếng Việt ↔ English và làm mới hộp thoại đang mở).
F3
Mở trình đơn Tùy chọn (OPTN): chèn mẫu hàm toán & biến nhớ (khi đứng ở ô nhập), tương tác MathCAT, cây cấu trúc, sao chép, lưu biến nhớ và mục Đổi ngôn ngữ nhanh.
F4 hoặc Alt+G
Chuyển đổi nhanh đơn vị góc Độ (Degree) ↔ Radian.
Shift+F4
Chuyển đổi nhanh định dạng đọc (lời đọc tự nhiên có cấu trúc theo ngôn ngữ đang chọn ↔ ký hiệu chuẩn quốc tế).
F5
Chuyển đổi giữa kết quả chính xác và xấp xỉ thập phân (S↔D).
F6
Phân tích kết quả nguyên hiện tại thành thừa số nguyên tố (FACT).
F7
Lưu kết quả vào thanh ghi nhớ (STO, sau đó nhấn A, B, C, D hoặc M).
F8
Xóa ô nhập liệu (AC), đặt lại bộ lọc trong Menu chính, hoặc xóa lịch sử khi ở hộp thoại Lịch sử.
Alt+M
Gọi giá trị từ bộ nhớ M (hoặc Ans) vào ô nhập liệu đang đứng.
Alt+I
Mở chế độ tương tác công thức MathML bằng MathCAT.
Alt+T / Alt+D
Mở cây cấu trúc toán học của kết quả (Alt+T); trong hộp thoại LaTeX, Alt+D mở cây cấu trúc đề bài.
Alt+B
Đọc các thông số trung gian (như biệt thức Δ, tổng/tích Viète, đỉnh parabol, điểm uốn bậc 3, định thức D, hệ số tương quan r...).
Alt+H / Alt+S
Xem báo cáo HTML/MathML (hoặc đề bài đang nhập trên biểu mẫu) trong Chế độ duyệt của NVDA với thẻ ngôn ngữ lang chuẩn (Alt+H), hoặc lưu thành tệp HTML (Alt+S).
Alt+C / Ctrl+Shift+C / Ctrl+Shift+T
Sao chép mã LaTeX / sao chép MathML / sao chép văn bản kết quả vào bộ nhớ tạm.
Alt+R / Ctrl+Lên, Ctrl+Xuống
Đọc lại kết quả (Alt+R); di chuyển và đọc từng dòng kết quả trong hộp thoại Kết quả.
Ctrl+F / Ctrl+Enter
Tìm nhanh chức năng song ngữ Việt – Anh trong Menu chính (Ctrl+F); thực thi tính toán trong bảng tính LaTeX (Ctrl+Enter).
Alt+Trái / Esc
Quay lại Menu hoặc quay lại sửa đề (Alt+Trái); đóng hộp thoại hoặc hủy phép tính LaTeX đang chạy (Esc).
6. Thiết lập tiện ích
Vào Trình đơn NVDA → Tùy chọn → Thiết lập → Casio Calculator để tùy chỉnh:
• Ngôn ngữ hiển thị và đọc toán của tiện ích: Chọn Tự động theo NVDA (mặc định – tự nhận Tiếng Việt khi NVDA để tiếng Việt và chuyển sang Tiếng Anh với các ngôn ngữ khác), Tiếng Việt hoặc English. Cơ chế ngôn ngữ này hoạt động hoàn toàn độc lập với ngôn ngữ giao diện chung của NVDA và có hiệu lực ngay lập tức mà không cần khởi động lại NVDA.
• Đơn vị góc mặc định: Độ (Degree) hoặc Radian.
• Định dạng hiển thị kết quả: Dạng tuyến tính dịch thành lời tự nhiên có cấu trúc (Tiếng Việt / Tiếng Anh) hoặc Chuẩn ký hiệu quốc tế.
• Số chữ số thập phân làm tròn (S↔D): Từ 2 đến 15 chữ số (mặc định: 8). Thay đổi có hiệu lực ngay lập tức.
• Phát âm bíp phản hồi: Bật/tắt tiếng bíp ngắn khi thao tác phím lệnh Casio.
• Quản lý thư viện toán: Xem trạng thái mpmath/sympy và nút tải/cài đặt lại.
Lịch sử và thanh ghi biến nhớ được lưu cục bộ trong tệp casio_fx_state.json tại thư mục cấu hình của NVDA và sẽ tự động được dọn sạch khi bạn gỡ cài đặt tiện ích.
7. Thay đổi nổi bật ở phiên bản 2027.1
• Hệ thống song ngữ Việt – Anh toàn diện (auto / vi / en): Bổ sung cơ chế chọn ngôn ngữ riêng cho tiện ích (mặc định Tự động theo NVDA), hỗ trợ đổi ngôn ngữ nóng trong Thiết lập, bằng phím Mũi tên Trái/Phải trong lớp lệnh NVDA+Alt+C / F2, hoặc ngay trong trình đơn OPTN (F3).
• Bộ đọc toán học & giao diện cập nhật tức thời: Đa ngôn ngữ hóa toàn bộ MathSpeechFormatter, trình duyệt cây MathML, bộ giải LaTeX/MathML, 18 chế độ máy tính khoa học, 26 chuyên đề toán phổ thông & đổi đơn vị, tìm kiếm nhanh Ctrl+F, biến Ans động và báo cáo HTML gắn thẻ lang chuẩn cho Chế độ duyệt NVDA.
• Nâng cấp toàn diện hệ phím lệnh MENU chuẩn Casio fx-580VN X, hỗ trợ biến nhớ Ans, A–D, M và chuyển đổi linh hoạt hệ góc Độ/Radian.
• Đồng bộ khóa thiết lập decimalPlaces, hoàn thiện hiển thị tập nghiệm bất phương trình đa thức và thống kê ghép nhóm.
• Đăng ký cấu hình chuẩn qua config.configSections và tối ưu tương thích cho NVDA 2026.1 – 2026.3.x cũng như nhánh NVDA 2027.1.
8. Bản quyền, Giấy phép & Tuyên bố minh bạch
1. Bản quyền tác giả & Giấy phép mã nguồn mở
Bản quyền (C) 2026 thuộc về NDC Team.
Tiện ích bổ sung này là phần mềm tự do mã nguồn mở, được phát hành theo các điều khoản của Giấy phép Công cộng GNU phiên bản 2 hoặc mới hơn (GNU GPL v2.0 or later). Xem toàn văn giấy phép trong tệp COPYING.txt đi kèm hoặc tại https://www.gnu.org/licenses/gpl-2.0.html.
2. Thư viện bên thứ ba & Kết nối mạng
• Bảng ánh xạ ký hiệu tex2unichar.py (đóng gói tại globalPlugins/casio_fx/engine/vendor/docmath/tex2unichar.py): Kế thừa từ dự án mã nguồn mở Docutils (tác giả Günter Milde, xây dựng từ dữ liệu LUCR Math), phát hành thuộc phạm vi công cộng (Public Domain).
• Thư viện toán học SymPy và mpmath: Phát hành theo giấy phép BSD 3-Clause (Bản quyền thuộc về SymPy Development Team và Fredrik Johansson cùng nhóm đóng góp mpmath). Hai thư viện này không đóng gói sẵn trong tệp .nvda-addon; chỉ khi người dùng xác nhận cài đặt, tiện ích mới tải gói chính thức từ PyPI (pypi.org / files.pythonhosted.org) và kiểm tra mã băm SHA-256 trên máy.
• Thành phần nền của NVDA (NVDA Core API, wxPython, MathCAT): Sử dụng thông qua giao diện lập trình công khai của NVDA theo giấy phép GNU GPL v2.0 trở lên. Xem danh sách đầy đủ trong tệp THIRD_PARTY_NOTICES.md.
3. Minh bạch về việc sử dụng Trí tuệ nhân tạo (AI)
Trong quá trình xây dựng, tái cấu trúc, nâng cấp hệ thống đa ngôn ngữ, rà soát kỹ thuật và biên soạn tài liệu cho dự án, nhóm tác giả có sử dụng sự hỗ trợ từ các công cụ Trí tuệ nhân tạo tạo sinh (Generative AI). Toàn bộ thiết kế kiến trúc, quy tắc đọc toán học song ngữ Việt – Anh, kiểm duyệt mã nguồn và kiểm thử khả năng tiếp cận thực tế trên NVDA đều do nhóm tác giả NDC Team trực tiếp thực hiện, phê duyệt và chịu trách nhiệm hoàn toàn về chức năng, tuân thủ bản quyền cũng như bảo trì lâu dài.
4. Tuyên bố miễn trừ về nhãn hiệu
Tên gọi “CASIO” và “fx-580VN X” là nhãn hiệu hoặc nhãn hiệu đã đăng ký của Casio Computer Co., Ltd. Tiện ích này là dự án hỗ trợ tiếp cận độc lập, phi lợi nhuận dành cho học sinh, sinh viên và giáo viên khiếm thị; dự án hoàn toàn không trực thuộc, không đại diện, không được tài trợ hay chứng nhận bởi Casio Computer Co., Ltd. Việc nhắc tới tên dòng máy và bố cục phím chỉ nhằm mục đích mô tả sự tương đồng về thao tác học tập quen thuộc.
