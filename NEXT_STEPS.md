# Các bước còn lại để nộp Day 14

## Demo trình bày

Từ gốc repo chạy `python demo/server.py`, mở http://127.0.0.1:8787. Không cần cài thêm thư viện. Demo dùng API Railway thật, key giữ tại server local; benchmark và ảnh observability đọc từ bằng chứng đã lưu. Kịch bản trình bày 3–5 phút và cách cấu hình máy khác: [demo/README.md](demo/README.md). Kiểm tra gateway 5/5 đạt; kiểm tra trình duyệt desktop/mobile và HTTP 200/401/429 tại `reports/demo-verification.json`.

## Đã hoàn thành trên máy

- Part 1–5: câu trả lời và bằng chứng trong `MISSION_ANSWERS.md`.
- Part 6: đầy đủ chức năng, script chấm gốc PASS 12/12, output trong `reports/part6-production-ready.txt`.
- Part 7: JSON load/eval, v2 fixed 23/23, quality-gate CI, CSV scaling, bốn ảnh observability, hai alert firing, trace/log tương ứng; báo cáo `BENCHMARK_REPORT.md`.
- Script chấm và golden dataset không bị sửa. Secret local nằm trong `.env` được gitignore.

## 1. Railway đã deploy thành công

Đã đăng nhập và deploy agent + Redis. URL: https://k5-l3b-day14-nguyenvantuan-2a202604121-deploymen-production.up.railway.app. Bốn kiểm tra public đã PASS. Không cần tạo lại project, Redis hoặc đăng nhập lại nếu phiên CLI còn hiệu lực. Chi tiết và cách redeploy tại [DEPLOYMENT.md](DEPLOYMENT.md).

## 2. Đã lưu ảnh dashboard Railway

Ảnh public health (`running.png`) và kết quả kiểm tra (`test.png`) đã được chuẩn bị. Đã lưu ảnh dashboard thật do người học cung cấp tại `screenshots/dashboard.png`, thấy agent và Redis đều Online.

Đã kiểm tra ảnh đúng project day14-nguyenvantuan, môi trường production, không lộ secret. Đủ 7 ảnh trong thư mục screenshots.

## 3. Kiểm tra repo và nộp LMS

Trên GitHub, bảo đảm repo Public và tên đúng mẫu của đề (DAY14 viết hoa):

```text
K5-L3B-DAY14-NguyenVanTuan-2A202604121-Deployment-Benchmark-Observability
```

Từ gốc repo, xem lại thay đổi và commit/push bằng tài khoản GitHub của người học:

```bash
git status --short
git diff --check
git add .
git commit -m "Complete Day 14 deployment benchmark and observability lab"
git push origin HEAD
```

Không đổi ngày commit, không force-push. Mở repo trong cửa sổ ẩn danh để kiểm tra người chấm truy cập được, sau đó nộp link repo trên LMS. Deadline theo SUBMISSION/Lab Coach; không tự suy ra gia hạn.

## Chạy lại local khi cần giải thích bài

```bash
source scripts/activate-wsl.sh
cd 06-lab-complete
docker compose -p k5-day14-final up -d --build --pull never
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
```

API key local nằm trong `.env`, khác với key bạn đặt trên cloud. Các stack thử nghiệm được dọn sau khi lưu bằng chứng; khi cần dashboard, vào `benchmark-observability/production` rồi chạy:

Nếu cổng 8000 đang được ứng dụng Windows sử dụng, chạy `HOST_PORT=18000 docker compose -p k5-day14-final up -d --build --pull never` và kiểm tra tại `http://localhost:18000`; không cần dừng ứng dụng đó.

```bash
docker compose -p k5-day14-observability up -d --build --pull never --scale agent=3
```

Grafana: http://localhost:3000, Prometheus: http://localhost:9090, Jaeger: http://localhost:16686, Locust: http://localhost:8089. Stack observability dùng mock API key trong `.env` riêng. Dừng bằng `docker compose -p <đúng-tên-project> down` tại thư mục tương ứng sau khi dùng.
