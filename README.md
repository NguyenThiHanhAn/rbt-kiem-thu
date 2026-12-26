# Vòng phản hồi kiểm thử theo rủi ro

Sổ rủi ro Excel → chọn ca có R ≥ 10 → chạy kịch bản giao diện → đối chiếu JUnit → bản sao sổ kèm đề xuất.

- Khi sổ rủi ro hoặc bộ kịch bản thay đổi, GitHub Actions tự chạy chế độ chọn lọc.
- Chạy tay: Actions → "RBT - vong phan hoi" → Run workflow, chọn `select` hoặc `all`.
- Kết quả từng lượt nằm trong phần Artifacts.

Lượt chạy báo đỏ (BLOCK) khi còn ca không đạt. Dịch vụ phía sau được thay thế trong trình duyệt.
