# Deployment Information

## Public URL

https://k5-l3b-day14-nguyenvantuan-2a202604121-deploymen-production.up.railway.app

**Platform:** Railway, environment production. Agent và Redis đều có deployment SUCCESS. Bản agent deploy từ code Part 6 đã đạt local PASS 12/12.

| Mục | Giá trị |
|---|---|
| Project | day14-nguyenvantuan |
| Project ID | 190a6b1e-b876-4f38-9f26-7d55061e18f7 |
| Agent service ID | 642232be-5473-4f56-aa15-69f46ed6ec81 |
| Redis service ID | 41ffafed-8464-4edb-aac1-ec793396e0d7 |
| Agent deployment ID | 300c8e5e-12ed-4cad-958e-cfd294794ae1 |
| Root Directory | /06-lab-complete |
| Build | Dockerfile multi-stage, tự detect Dockerfile |
| Health check | /health |
| Domain target port | 8080, khớp PORT Railway cấp |

[Project dashboard](https://railway.com/project/190a6b1e-b876-4f38-9f26-7d55061e18f7)

## Kiểm tra public thực tế

Thời điểm kiểm tra: 17:31:58 ngày 26/11/2026 (GMT+7); timestamp UTC gốc nằm trong file JSON. Các kiểm tra được thực hiện qua HTTPS public, không phải localhost. Đã kiểm tra cả status và nội dung response health/ready/answer.

| Endpoint | Xác thực | HTTP | Kết quả |
|---|---|---|---|
| GET /health | Không key | 200 | PASS |
| GET /ready | Không key | 200 | PASS |
| POST /ask | Không key | 401 | PASS |
| POST /ask | Có key (đã che) | 200 | PASS |

Bằng chứng: [reports/public-deployment-check.json](reports/public-deployment-check.json), [reports/railway-deployment.json](reports/railway-deployment.json).

## Biến môi trường trên nền tảng

| Biến | Cách đặt |
|---|---|
| AGENT_API_KEY | Secret ngẫu nhiên riêng cho cloud, truyền qua stdin; không ghi vào code hoặc báo cáo |
| REDIS_URL | Reference `${{Redis.REDIS_URL}}` tới Redis cùng project |
| ENVIRONMENT | production |
| RATE_LIMIT_PER_MINUTE | 10 |
| DAILY_BUDGET_USD | 1.0 |
| LOG_LEVEL | INFO |
| MAX_TOKENS | 512 |
| PORT | Railway cấp 8080; app và Docker CMD đọc environment |

Key cloud lưu local tại `06-lab-complete/.env.railway.local` để người học tự kiểm tra, được gitignore và không upload trong gói source. Key này khác key `.env` dùng cho Compose local. Không chụp tab Variables hoặc commit các file env.

## Chạy lại kiểm tra

Trong Ubuntu, từ gốc repo, nạp key local kín rồi gọi script:

```bash
source scripts/activate-wsl.sh
set -a
source 06-lab-complete/.env.railway.local
set +a
python scripts/check-public.py https://k5-l3b-day14-nguyenvantuan-2a202604121-deploymen-production.up.railway.app
```

Script chỉ hiển thị endpoint/status, không in key. Hoặc chỉ kiểm public health:

```bash
curl -i https://k5-l3b-day14-nguyenvantuan-2a202604121-deploymen-production.up.railway.app/health
curl -i https://k5-l3b-day14-nguyenvantuan-2a202604121-deploymen-production.up.railway.app/ready
```

## Cấu hình và cách deploy lại

Railway hiện không cho service mới opt-in `railway.toml`; API Builder cũng không có enum DOCKERFILE. Vì vậy giữ `railway.toml` theo hợp đồng bài lab, còn service đang chạy dùng settings Root Directory/Dockerfile/healthcheck thiết lập qua API. Deployment manifest xác nhận build thực tế là DOCKERFILE. Railway auto-detect Dockerfile, không cần ép enum Builder.

Lần upload trực tiếp từ `/mnt/d` gặp BuildKit `exclude-patterns` lỗi non-printable ASCII. Đã tạo gói source tối thiểu trên filesystem Linux `/tmp`, chuẩn hóa CRLF thành LF, không đưa env/secret vào archive. Manifest hash tại `reports/railway-deploy-source-manifest.json`. Chạy lại bằng script đã chuẩn bị:

```bash
source scripts/activate-wsl.sh
python scripts/deploy-railway.py --project 190a6b1e-b876-4f38-9f26-7d55061e18f7 --service 642232be-5473-4f56-aa15-69f46ed6ec81
```

Sau upload cần đợi deployment SUCCESS và kiểm lại public URL. Nếu dùng GitHub autodeploy, push đầy đủ code và giữ Root Directory /06-lab-complete. [Railway IaC hiện tại](https://docs.railway.com/infrastructure-as-code) mô tả thay thế Config as Code; bản lab vẫn giữ TOML cho script chấm.

## Screenshots

- `screenshots/running.png`: trình duyệt truy cập health trên domain public.
- `screenshots/test.png`: trình duyệt hiển thị file kết quả kiểm tra HTTPS thực tế đã che key, không phải ảnh terminal curl.
- `screenshots/dashboard.png`: dashboard tài khoản Railway thấy agent và Redis đang chạy. Đã lưu ảnh dashboard thật do người học cung cấp tại `screenshots/dashboard.png`, thấy agent và Redis đều Online.

## So sánh Render

Render Blueprint thay thế tại `06-lab-complete/render.yaml` mô tả web Docker và Key Value, sinh API key bằng generateValue và nối Redis bằng fromService. Chưa deploy Render. Railway đang dùng service settings/API cho build và reference Redis; Render YAML khai báo nhiều resource và liên kết trong một file. Cả hai dùng environment, Dockerfile và health check. Nguồn: [Railway Redis](https://docs.railway.com/databases/redis), [Render Blueprint](https://render.com/docs/blueprint-spec).
