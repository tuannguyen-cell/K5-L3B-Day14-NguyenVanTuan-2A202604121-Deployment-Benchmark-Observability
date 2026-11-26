# Day 14 · Agent Control Room

Demo chạy trên máy người trình bày, gọi API Railway thật. Không cần cài thư viện Python hoặc Node. Giao diện tiếng Việt, đáp ứng màn hình nhỏ, không dùng CDN.

## Mở demo

Trong PowerShell tại gốc repo:

```powershell
python demo/server.py
```

Mở **http://127.0.0.1:8787** trong trình duyệt. Giữ terminal đang chạy; Ctrl+C để dừng. Nếu cổng bận: `python demo/server.py --port 8788`, rồi mở đúng địa chỉ được in ra. Dùng `127.0.0.1`, không dùng tên host khác.

Ubuntu WSL cũng chạy được bằng `python3 demo/server.py`, nhưng phải có file key local trên cùng checkout.

Server tự đọc key cloud từ `06-lab-complete/.env.railway.local` (bị gitignore). Máy khác cần tự đặt `AGENT_API_KEY` trong môi trường của process hoặc tạo file local này. Không gửi key qua chat, không chụp file key và không commit file env. URL Railway đọc từ `reports/public-deployment-check.json`.

## Kịch bản trình bày 3–5 phút

1. Mở trang: kiểm tra thật `/health` và `/ready`, xem HTTP 200 trong nhật ký. Nút Kiểm tra hệ thống có thể chạy lại; không tự polling.
2. Gửi câu hỏi: server demo gắn key và gửi tới Railway. Trình duyệt chỉ nhận câu trả lời, thời gian toàn lượt gọi và token/chi phí mock ước tính.
3. Nhấn **Thử request thiếu key**: request thật không có header key, kỳ vọng 401. Không phải lỗi cấu hình của demo.
4. Nhấn **Chạy thử giới hạn** một lần: tối đa 12 request tuần tự. Kỳ vọng có 429 vì quota 10 request/phút/key. Quota chia sẻ với mọi client dùng cùng key; request hỏi đáp trước đó cũng tính vào quota. Có thể tất cả bị 429 nếu quota đã cạn. Không tự reset Redis; chờ cửa sổ 60 giây rồi thử lại. Nếu thấy 402, daily budget đã hết; không tăng ngân sách tự động.
5. Cuộn xem số liệu local đã lưu: eval 23/23, RPS và p95 theo concurrency, bao gồm C100 FAIL. Mở ảnh Grafana, Jaeger và alert để giải thích. Ảnh không phải dashboard đang chạy trực tiếp.

Production Part 6 dùng mock LLM, nên không kỳ vọng câu trả lời thông minh hoặc giống agent eval Part 7. Benchmark/eval hiển thị thuộc agent observability v2 local, không suy ra hiệu năng Railway. Chi phí demo là chi phí token giả lập của lab, không phải hóa đơn Railway.

## Phạm vi bảo vệ

Gateway chỉ bind loopback, chặn Host khác và yêu cầu Origin cùng trang cùng custom header cho POST. Không expose key qua HTML/JSON; không ghi câu hỏi, header hoặc key vào log. Chỉ forward endpoint cố định, không nhận URL từ trình duyệt, không proxy redirect sang host khác. Mỗi lần chỉ một thao tác hỏi đáp/thử quota; không tự retry. Đây là công cụ trình bày local, không publish gateway có key dùng chung lên Internet.

Kiểm tra gateway bằng upstream giả lập, không dùng quota cloud:

```powershell
python -m unittest discover -s demo -p "test_*.py" -v
```

Đóng tab không dừng server. Không chia sẻ terminal có biến môi trường chứa secret.
