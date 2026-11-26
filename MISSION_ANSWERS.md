# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns

| Đoạn code / dòng | Vấn đề | Hậu quả khi deploy |
|---|---|---|
| `develop/app.py:17–18`: `OPENAI_API_KEY`, `DATABASE_URL` | Hardcode thông tin xác thực trong source. Các giá trị trong bài là ví dụ giả. | Nếu áp dụng cách này với secret thật, push repo sẽ làm lộ key và mật khẩu; đổi secret còn phải sửa code. Nên đọc từ biến môi trường. |
| `develop/app.py:21–22`: `DEBUG = True`, `MAX_TOKENS = 500` | Cấu hình cố định trong code, không đọc từ environment. Riêng biến `DEBUG` được khai báo nhưng không dùng để điều khiển server. | Khó thay đổi cấu hình giữa dev và production khi giữ nguyên bản build; muốn đổi giới hạn token phải sửa source. |
| `develop/app.py:33, 38`: `print(...)` | Log bằng print, thiếu cấu trúc và cấp độ log. | Khó lọc lỗi, tổng hợp và theo dõi request trên hệ thống giám sát; nên dùng logging với các trường JSON rõ ràng. |
| `develop/app.py:34`: `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` | Ghi API key vào log. | Với key thật, người có quyền đọc log có thể lấy key để sử dụng trái phép. Không ghi secret vào log. |
| `develop/app.py:25–39`: chỉ có route `/` và `/ask`, không có `/health` | Thiếu endpoint liveness riêng. | Nền tảng không có endpoint `/health` theo quy ước để kiểm tra agent còn hoạt động và quyết định restart. |
| `develop/app.py:51`: `host="localhost"` | Server chỉ bind địa chỉ loopback. | Khi chạy trong container, reverse proxy hoặc dịch vụ bên ngoài container không truy cập được listener này; thường cần bind `0.0.0.0`. |
| `develop/app.py:52`: `port=8000` | Port cố định, không đọc biến `PORT`. | Có thể không khớp cổng mà nền tảng cloud cấp cho ứng dụng, khiến health check hoặc routing thất bại. |
| `develop/app.py:53`: `reload=True` | Bật cơ chế theo dõi thay đổi source và tự restart server. | Tốn tài nguyên và có thể restart ngoài ý muốn khi file thay đổi; phù hợp lúc phát triển, cần tắt khi deploy production. |
| Toàn file: không có lifespan/shutdown logic riêng | Chưa có bước cleanup tài nguyên do ứng dụng quản lý khi shutdown. Uvicorn vẫn có cơ chế shutdown mặc định. | Khi mở rộng agent với kết nối Redis/database hoặc tài nguyên khác, cần đóng chúng đúng cách trong lifespan; không thể chỉ dựa vào việc app chạy được để kết luận đã xử lý đủ shutdown. |

Các số dòng trên thuộc `01-localhost-vs-production/develop/app.py`.

### Exercise 1.2: Chạy bản develop

Chạy server trong Ubuntu WSL2, sau khi kích hoạt môi trường Python Linux:

```bash
cd 01-localhost-vs-production/develop
python app.py
```

Lệnh kiểm tra từ terminal PowerShell thứ hai:

```powershell
curl.exe -i -X POST "http://localhost:8000/ask?question=Hello"
```

Kết quả gọi lại API trên server đang chạy ngày 26/11/2026 (lần kiểm tra này do AI thực hiện bằng Python HTTP client, cùng URL và method):

```http
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:17:14 GMT
server: uvicorn
content-length: 95
content-type: application/json
connection: close

{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Bằng chứng lưu tại [reports/part1-develop-http.txt](reports/part1-develop-http.txt). Endpoint develop nhận `question` qua query string. HTTP 200 và JSON có trường `answer` xác nhận bản develop trả lời được.

Sau khi kiểm tra, đã gửi SIGINT (tương đương Ctrl+C) tới đúng tiến trình `python app.py` trong thư mục develop và xác nhận cổng 8000 không còn lắng nghe, sẵn sàng chạy bản production.

### Exercise 1.3: So sánh

| Feature | Develop | Production | Vì sao quan trọng? |
|---|---|---|---|
| Config | `OPENAI_API_KEY`, `DATABASE_URL`, `DEBUG`, `MAX_TOKENS` được đặt trực tiếp trong `develop/app.py`. | `production/config.py` tập trung cấu hình trong `Settings`, đọc `os.getenv()` và chuyển kiểu cho port, debug, giới hạn token. `validate()` yêu cầu API key khi `ENVIRONMENT=production`. | Có thể dùng cùng source với các cấu hình khác nhau giữa dev và production; tránh ghi secret thật vào code và phát hiện sớm cấu hình bắt buộc bị thiếu. |
| Health check | Chỉ có `/` và `/ask`; không có endpoint health/readiness riêng. | Có `/health` trả trạng thái, uptime, version, environment và timestamp; `/ready` trả 200 khi cờ `is_ready` bật, ngược lại trả 503. | Liveness giúp nền tảng xác định khi nào cần restart; readiness giúp quyết định khi nào chuyển traffic đến agent. Bản mẫu chỉ kiểm tra readiness bằng cờ, chưa kiểm tra Redis/database thật. |
| Logging | Dùng `print()` cho câu hỏi, câu trả lời và cả API key. | Dùng `logging` và `json.dumps()` cho các event như startup, agent_request, agent_response; log độ dài câu hỏi và câu trả lời, không log key. | Log có event và trường dữ liệu giúp tra cứu, phân tích sự cố dễ hơn, đồng thời tránh lộ secret. Cấu hình logging của bản mẫu vẫn cần hoàn thiện để đảm bảo mọi dòng là JSON hợp lệ. |
| Shutdown | Không có lifespan hoặc cleanup riêng trong ứng dụng; vẫn dùng cơ chế shutdown mặc định của Uvicorn. | Có `lifespan()` cho startup/shutdown; khi shutdown đặt `is_ready=False` và ghi log. Có handler SIGTERM để ghi nhận signal; phần chờ request do Uvicorn quản lý. | Cho phép bổ sung việc đóng kết nối và giải phóng tài nguyên đúng lúc, giảm rủi ro mất công việc khi deploy/restart. `time.sleep(0.1)` trong mẫu chỉ mô phỏng cleanup, chưa chứng minh request đang chạy sẽ luôn hoàn tất. |
| Host và port | `host="localhost"`, `port=8000` cố định. | Đọc `settings.host`, `settings.port` từ `HOST`, `PORT`; host mặc định là `0.0.0.0`. | Listener có thể nhận traffic từ ngoài container và khớp port do nền tảng cloud cấp. |
| Reload khi chạy server | Luôn bật `reload=True`; biến `DEBUG` không điều khiển tùy chọn này. | Dùng `reload=settings.debug`; mặc định `DEBUG=false`. | Tránh theo dõi file và restart ngoài ý muốn khi chạy production, nhưng vẫn cho phép bật reload trong lúc phát triển. |
| Input của `POST /ask` | Nhận `question` qua query string: `/ask?question=Hello`. | Đọc JSON body bằng `await request.json()`, lấy trường `question`; JSON object thiếu câu hỏi hoặc câu hỏi rỗng trả 422. | Client phải gửi đúng hợp đồng API. JSON body giúp mở rộng cấu trúc request; bản mẫu chưa bắt lỗi JSON rỗng/sai định dạng nên trường hợp đó vẫn có thể trả 500. |

Kiểm tra thực tế: bản production đã trả **200** cho `GET /health` và `POST /ask` khi gửi JSON `{"question":"Hello"}`. Gửi POST chỉ có query string, không có JSON body, đã gây **500** do lỗi đọc JSON. Vì vậy tên thư mục `production` thể hiện hướng cải tiến của ví dụ; cần tiếp tục kiểm tra logging, input validation và shutdown trước khi kết luận ứng dụng đã sẵn sàng vận hành thực tế.

Lệnh kiểm tra bản production trong Ubuntu:

```bash
curl -i http://localhost:8000/health
curl -i -X POST http://localhost:8000/ask -H 'Content-Type: application/json' -d '{"question":"Hello"}'
```

## Part 2: Docker

### Exercise 2.1: Đọc Dockerfile develop

1. **Base image:** `python:3.11`, gồm môi trường hệ điều hành và Python 3.11; đây là bản full, chưa phải slim.
2. **Working directory:** `WORKDIR /app` đặt thư mục làm việc trong container là `/app`. Các lệnh `RUN`, đường dẫn đích tương đối của `COPY` và lệnh khởi động được thực hiện theo thư mục này.
3. **Copy requirements trước code:** layer cài dependencies có thể được tái sử dụng khi source thay đổi nhưng `requirements.txt` và các bước trước đó giữ nguyên. `pip install --no-cache-dir` tắt cache của pip, không tắt Docker layer cache.
4. **CMD và ENTRYPOINT:** `CMD` cung cấp lệnh hoặc tham số mặc định, có thể bị thay bằng lệnh sau tên image trong `docker run`. `ENTRYPOINT` xác định chương trình chính; với exec form, các tham số truyền sau tên image thường được nối vào chương trình đó, và có thể đổi entrypoint bằng `--entrypoint`. Dockerfile develop dùng `CMD ["python", "app.py"]`.

### Exercise 2.2: Build và chạy container develop

Build từ gốc repository vì các đường dẫn `COPY` tính từ build context:

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run --rm --name day14-develop -p 8000:8000 my-agent:develop
```

Lệnh kiểm tra trong Ubuntu:

```bash
curl -i -X POST 'http://localhost:8000/ask?question=Hello'
```

Build develop đã hoàn tất; người học xác nhận chạy được container và tiếp tục sang bản advanced. Lần build đầu gặp Docker Hub 429 khi tải base image; đã tải Python chính thức từ Amazon ECR Public và gắn tag local `python:3.11` để build lại. Source ứng dụng và Dockerfile develop giữ nguyên.

### Exercise 2.3: Multi-stage và so sánh dung lượng

```bash
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker images my-agent
```

Số đo do người học chạy và cung cấp ngày 26/11/2026:

| Image | ID | DISK USAGE | CONTENT SIZE |
|---|---|---:|---:|
| `my-agent:develop` | `fcf895435fe4` | 1.67 GB | 426 MB |
| `my-agent:advanced` | `3ee22d13302c` | 240 MB | 57.4 MB |

So sánh trên cùng cột DISK USAGE, quy đổi 1.67 GB thành 1670 MB:

`(1670 - 240) / 1670 × 100% ≈ 85.6%` giảm dung lượng.

Nếu so riêng cột CONTENT SIZE: `(426 - 57.4) / 426 × 100% ≈ 86.5%`. Hai phép tính dùng các cột khác nhau; không trộn DISK USAGE với CONTENT SIZE. Kết quả xấp xỉ vì số hiển thị đã làm tròn.

**Giải thích:** stage `builder` dùng `python:3.11-slim`, cài `gcc`, `libpq-dev` và dependencies Python vào `/root/.local`. Stage `runtime` bắt đầu lại từ `python:3.11-slim`, chỉ nhận thư viện đã cài và code cần chạy, không nhận các công cụ build của builder. So với bản develop dùng Python full, cả base slim và việc tách công cụ build khỏi runtime đều góp phần giảm dung lượng. Runtime còn chạy bằng user `appuser`, có `HEALTHCHECK` và chạy Uvicorn với hai worker.

Chạy và kiểm tra container advanced:

```bash
docker run --rm --name day14-advanced -p 8000:8000 my-agent:advanced
# Trong terminal khác:
curl -i http://localhost:8000/health
curl -i -X POST http://localhost:8000/ask -H 'Content-Type: application/json' -d '{"question":"Hello"}'
```

Kết quả thực tế do người học cung cấp:

```http
GET /health
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:49:26 GMT

{"status":"ok","uptime_seconds":32.5,"version":"2.0.0","timestamp":"2026-11-26T08:49:26.812768"}

POST /ask
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:49:33 GMT

{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Container advanced đã phục vụ được health check và câu hỏi JSON; đây là kiểm tra container trực tiếp trên cổng 8000, chưa phải kết quả qua Nginx của Exercise 2.4.

### Exercise 2.4: Docker Compose stack

Stack trong `02-docker/production/docker-compose.yml` có bốn service:

```mermaid
flowchart LR
    Client[Client] -->|HTTP cổng 80| Nginx[Nginx]
    Nginx -->|agent:8000| Agent[Agent FastAPI]
    Agent -. REDIS_URL .-> Redis[Redis cổng 6379]
    Agent -. QDRANT_URL .-> Qdrant[Qdrant cổng 6333]
```

Nginx nhận HTTP và proxy tới agent trên network `internal`. Agent nhận URL kết nối Redis và Qdrant qua environment, đợi hai service này healthy trước khi khởi động. Redis và Qdrant dùng named volume để lưu dữ liệu; không publish port trực tiếp ra host. Các đường nét đứt thể hiện kết nối đã cấu hình: `main.py` hiện dùng mock LLM và chưa thực hiện truy vấn Redis/Qdrant. Compose hiện chạy một container agent, bên trong có hai worker Uvicorn; comment "2 replicas" không tương đương hai container trong cấu hình này.

Lệnh chạy từ `02-docker/production/`:

```bash
docker compose -p k5-day14-docker up -d --build --pull never
docker compose -p k5-day14-docker ps
curl -i http://localhost/health
curl -i -X POST http://localhost/ask -H 'Content-Type: application/json' -d '{"question":"Hello"}'
```

Lần đầu pull Nginx gặp Docker Hub 429, khiến quá trình tải Qdrant bị ngắt. Đã tải Nginx chính thức từ `public.ecr.aws/docker/library/nginx:alpine` và Qdrant v1.9.0 từ Google cache `mirror.gcr.io/qdrant/qdrant:v1.9.0`, rồi gắn tag local khớp Compose. `--pull never` sử dụng các image đã có trên máy; không dùng khi chưa tải đủ image. Cảnh báo `version is obsolete` không phải nguyên nhân lỗi; Compose vẫn đọc được file.

Kết quả kiểm tra ngày 26/11/2026 do AI thực hiện sau khi khắc phục pull image:

| Service | Trạng thái |
|---|---|
| agent | Up, healthy |
| redis | Up, healthy |
| qdrant | Up, healthy |
| nginx | Up, publish cổng 80 và 443 |

`GET http://localhost/health` và `POST http://localhost/ask` đều trả **200 OK**, response header có **`Server: nginx`**, xác nhận request đi qua reverse proxy. Lần kiểm tra `/health` trả `status=ok`, `version=2.0.0`; `/ask` trả câu trả lời mock. Output đầy đủ được lưu tại [reports/part2-compose-check.txt](reports/part2-compose-check.txt).

Stack chỉ cấu hình Nginx listen HTTP cổng 80; publish cổng 443 chưa có nghĩa HTTPS đã hoạt động vì chưa có listener TLS và certificate. Lệnh dừng sau khi kiểm tra:

```bash
docker compose -p k5-day14-docker down
```

## Part 3: Cloud Deployment

### Railway và trạng thái deploy

Đã deploy agent Part 6 lên Railway cùng Redis. URL public: https://k5-l3b-day14-nguyenvantuan-2a202604121-deploymen-production.up.railway.app. Agent deployment `300c8e5e-12ed-4cad-958e-cfd294794ae1` và Redis đều SUCCESS. Đã kiểm HTTPS: health 200, ready 200, ask thiếu key 401, ask đúng key 200; key đã che và không nằm trong repo. Xem [DEPLOYMENT.md](DEPLOYMENT.md), `reports/public-deployment-check.json` và `reports/railway-deployment.json` để đối chiếu. Đã lưu ảnh dashboard thật do người học cung cấp tại `screenshots/dashboard.png`, thấy agent và Redis đều Online.

### So sánh Railway và Render

Railway TOML khai báo builder DOCKERFILE, đường dẫn Dockerfile, health check `/health` và restart policy cho agent. Redis là service riêng trong project, liên kết qua environment reference. Render Blueprint YAML có thể mô tả cả web service và Redis Key Value cùng lúc, kết nối bằng `fromService`, sinh secret bằng `generateValue`. File Render thay thế trong `06-lab-complete/render.yaml` trỏ Root Directory tới Part 6, không đặt secret thật. Cả hai chạy cùng Docker image và đọc PORT/environment trên nền tảng. Chỉ Railway là mục tiêu deploy chính, chưa tạo tài nguyên Render.

### Exercise 3.3: Đọc pipeline Cloud Run

1. `cloudbuild.yaml` chạy cài requirements và pytest trước khi build image; cần cấu hình trigger push để tự động chạy.
2. Build Docker image có tag commit SHA và latest, push các tag lên registry sau khi bước test/build thành công.
3. Bước deploy gọi `gcloud run deploy` ở `asia-southeast1`, cấu hình tài nguyên, min/max instance, timeout và secret từ Secret Manager.
4. `service.yaml` mô tả concurrency, autoscaling, tài nguyên, biến môi trường/secret cùng liveness `/health` và startup `/ready`; không cần tài khoản GCP/deploy Cloud Run trong lịch K5.

## Part 4: API Security

### Exercise 4.1: API Key authentication

Server develop được chạy trong Ubuntu WSL2, dùng `AGENT_API_KEY` truyền qua environment. Các request gửi JSON body `{"question":"Hello"}` tới `POST /ask`.

Trong `04-api-gateway/develop/app.py`, `APIKeyHeader(name="X-API-Key", auto_error=False)` đọc key từ header; `Depends(verify_api_key)` bảo vệ `/ask`. Hàm `verify_api_key()` so sánh header với `API_KEY` lấy từ `os.getenv("AGENT_API_KEY", ...)`. Thiếu key trả 401; key khác cấu hình trả 403; đúng key mới chạy endpoint. `/health` và `/` là endpoint public.

Kết quả gọi lại server thực tế ngày 26/11/2026 do AI thực hiện để lưu bằng chứng (không phải trích lịch sử terminal của người học):

| Trường hợp | HTTP status thực tế | Kết quả |
|---|---|---|
| Không gửi `X-API-Key` | 401 Unauthorized | Từ chối, báo thiếu API key |
| Gửi key sai | 403 Forbidden | Từ chối, báo key không hợp lệ |
| Gửi key đúng (đã che trong bằng chứng) | 200 OK | Trả về câu hỏi và câu trả lời mock |

```http
Không có key:
HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

Key sai:
HTTP/1.1 403 Forbidden
{"detail":"Invalid API key."}

Key đúng [REDACTED]:
HTTP/1.1 200 OK
{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

Output kèm header và thời gian được lưu tại [reports/part4-api-key-check.txt](reports/part4-api-key-check.txt). Mã 403 cho key sai là hành vi của bản mẫu Part 4 develop; yêu cầu thiếu/sai key đều 401 của Part 6 là hợp đồng riêng khi xây final project.

**Rotate key:** thay `AGENT_API_KEY` trong environment rồi restart agent, đồng thời cập nhật client dùng key mới. Vì `API_KEY` được đọc khi import module, đổi biến môi trường không tự cập nhật process đang chạy. Không ghi key thật vào code hoặc bài nộp. Bản demo còn in key khi startup nên phải che phần này nếu chụp log.

### Exercise 4.2: JWT authentication

Người học đã lấy JWT bằng tài khoản demo `student` tại `POST /auth/token` rồi dùng header `Authorization: Bearer <token>` để gọi `/ask`. Trong `auth.py`, server ký JWT bằng HS256; payload có `sub` (username), `role`, `iat`, `exp`. Token có thời hạn 60 phút. `verify_token()` kiểm tra chữ ký và thời hạn trước khi cho phép endpoint xử lý.

Kiểm tra lại trên server đang chạy ngày 26/11/2026 do AI thực hiện:

| Trường hợp | HTTP status | Kết quả |
|---|---|---|
| `POST /ask` không có JWT | 401 | Yêu cầu header Authorization Bearer |
| `POST /auth/token` với thông tin demo hợp lệ | 200 | Trả token bearer, thời hạn 60 phút; token đã che trước khi lưu |
| `POST /ask` với JWT hợp lệ, còn quota | 200 | Trả câu trả lời mock và thông tin usage |

Ví dụ response thật khi không có JWT:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer

{"detail":"Authentication required. Include: Authorization: Bearer <token>"}
```

Request đầu tiên của lần kiểm tra lại với JWT hợp lệ trả 200 và `usage.requests_remaining=9`. Chi tiết header/body được lưu trong [reports/part4-jwt-rate-limit.json](reports/part4-jwt-rate-limit.json); không lưu token hoặc phần hint chứa tiền tố token.

### Exercise 4.3: Rate limiting

`rate_limiter.py` lưu timestamp từng request trong `deque` theo username. Mỗi lần gọi, limiter xóa timestamp nằm ngoài cửa sổ 60 giây, đếm request còn lại và từ chối nếu đã đạt giới hạn. Đây là sliding window dựa trên timestamp, không phải token bucket.

- User (`student`): 10 request trong 60 giây.
- Admin (`teacher`): dùng limiter riêng với 100 request trong 60 giây; không được miễn giới hạn hoàn toàn.
- Vượt quota: HTTP 429, có header `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`.
- State của bản demo nằm trong RAM của process; restart sẽ mất state và nhiều worker không chia sẻ quota. Part 6 cần chuyển state sang Redis.

Người học xác nhận đã chạy thành công vòng lặp curl. Lần chạy lại độc lập để lưu bằng chứng trên cùng server thu được:

```text
Request 1–10:  HTTP 200 (10 request)
Request 11–20: HTTP 429 (10 request)
```

Response của request 11 trong lần kiểm tra lại:

```http
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 09:10:15 GMT
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
retry-after: 59

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

`Retry-After` là số giây cần chờ tại thời điểm response, không phải luôn 60. Cấp JWT mới không làm reset quota vì limiter dùng username, không dùng chuỗi token, làm khóa.

### Exercise 4.4: Cost guard

Trong bản mẫu `production/cost_guard.py`, `check_budget(user_id)` chạy trước lời gọi mock LLM; `record_usage()` cộng input/output token sau khi có câu trả lời. Chi phí được tính bằng token chia 1000, nhân giá tương ứng được khai báo trong code. Đây là giá mô phỏng của bài, không phải hóa đơn API thật.

- Ngân sách mỗi user: 1 USD/ngày. Chi phí đã ghi nhận đạt hoặc vượt ngưỡng thì trả 402.
- Ngân sách tổng service: 10 USD/ngày. Khi đạt hoặc vượt ngưỡng, bản mẫu trả 503.
- Khi user đạt 80% ngân sách, ghi warning.
- `GET /me/usage` trả số request, token, chi phí đã dùng và ngân sách còn lại của user.

`UsageRecord` được tạo lại khi ngày đổi cho từng user. Tuy nhiên `_global_today` chưa được dùng để reset `_global_cost`, nên cơ chế reset ngân sách tổng theo ngày của demo chưa đầy đủ. State nằm trong RAM, mất khi restart. Muốn bảo vệ ngân sách khi scale cần lưu chung trong Redis/database, có khóa theo ngày/tháng, reset/TTL và cập nhật nguyên tử. Để giới hạn 10 USD/tháng như tình huống Exercise 4.4 trong CODE_LAB, dùng khóa chi phí theo user và tháng, so sánh chi phí hiện tại cộng ước tính request với ngưỡng trước khi gọi LLM, rồi ghi nhận chi phí thực tế. Bản mẫu hiện dùng ngưỡng theo ngày và chưa dự trù chi phí request sắp chạy, nên một request có thể làm vượt ngưỡng trước khi lần gọi tiếp theo bị chặn.

Rate limit bảo vệ tốc độ/tải; cost guard bảo vệ ngân sách. Một request dài vẫn có thể tốn nhiều tiền dù không vượt số request/phút, vì vậy cần cả hai.

Lần đọc usage thực tế sau kiểm tra JWT/rate limit trả 200, user `student` có 20 request được ghi nhận từ các lần chạy trên cùng process, 40 input token, 604 output token, cost 0.000368 USD, còn 0.999632 USD. Đây là tổng tích lũy gồm các lần người học chạy trước đó và lần AI kiểm tra lại, không phải 20 request thành công trong vòng lặp 20 request vừa lưu. Chưa gây vượt budget để kiểm tra 402 qua HTTP.

Lưu ý đọc kết quả: trường `usage.budget_remaining_usd` trong response `/ask` của bản mẫu đang gán nhầm `usage.total_cost_usd` (chi phí đã dùng). Muốn xem số tiền còn lại, dùng trường `budget_remaining_usd` của `GET /me/usage`.

## Part 5: Scaling & Reliability

### Exercise 5.1: Health check và readiness

Trong `05-scaling-reliability/develop/app.py`, `/health` báo trạng thái process, uptime, version, environment và tình trạng bộ nhớ. `/ready` kiểm tra cờ `_is_ready`, trả 200 khi sẵn sàng và 503 khi cờ tắt. Lifespan bật cờ sau startup và tắt cờ trong shutdown; đây là readiness mô phỏng, chưa kiểm tra database/Redis thật.

Người học đã chạy các endpoint. Lần AI kiểm tra lại trên server đang chạy ngày 26/11/2026 thu được:

```http
GET /health
HTTP/1.1 200 OK
{"status":"ok","uptime_seconds":218.3,"version":"1.0.0","environment":"development","timestamp":"2026-11-26T09:17:52.752374+00:00","checks":{"memory":{"status":"ok","used_percent":13.9}}}

GET /ready
HTTP/1.1 200 OK
{"ready":true,"in_flight_requests":1}
```

`in_flight_requests=1` ở response `/ready` có thể chính là request kiểm tra readiness, vì middleware đếm cả request này. Liveness dùng để quyết định restart process; readiness dùng để quyết định chuyển traffic đến instance. Process còn sống chưa có nghĩa đã sẵn sàng phục vụ.

### Exercise 5.2: Graceful shutdown

Người học gửi request `/ask` chạy nền, đợi 0.5 giây rồi gửi SIGTERM đến PID 5409 của server develop. Mock LLM trong phần này có delay khoảng 3 giây. Lệnh chạy từ gốc repo:

```bash
curl -sS -i -X POST 'http://localhost:8000/ask?question=Hello' > reports/part5-graceful-response.txt 2>&1 &
REQUEST_PID=$!
sleep 0.5
kill -TERM 5409
wait "$REQUEST_PID"
cat reports/part5-graceful-response.txt
```

PID 5409 là tiến trình đã xác định trong lần thực hành này; khi chạy lại phải lấy PID mới của đúng server.

Response thực tế trong [reports/part5-graceful-response.txt](reports/part5-graceful-response.txt):

```http
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 09:20:44 GMT
server: uvicorn
content-length: 95
content-type: application/json

{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Sau khi người học hoàn tất lệnh, AI kiểm tra lại: PID 5409 không còn tồn tại và cổng 8000 không còn listener. Kết quả cho thấy request vẫn nhận đủ response 200 và process đã thoát sau thử nghiệm SIGTERM. Log shutdown trong terminal server chưa được lưu vào file; không dùng kết quả này để khẳng định đã đo exit code hoặc thời gian shutdown cụ thể.

Trong code, Uvicorn có `timeout_graceful_shutdown=30`; middleware đếm `_in_flight_requests`, lifespan thực hiện startup/shutdown và handler ghi log signal. SIGTERM cho phép ứng dụng xử lý shutdown; SIGKILL dừng ngay và không thể bắt để cleanup. Mock LLM hiện dùng `time.sleep()` trong endpoint async, nên thí nghiệm một request này chưa chứng minh khả năng xử lý nhiều request đồng thời.

### Exercise 5.3: Stateless design với Redis

Nếu lưu conversation trong dict của từng agent, request tiếp theo tới instance khác sẽ không thấy lịch sử. Bản production đưa session vào Redis dùng chung: `save_session()` serialize JSON và gọi `SETEX session:<session_id>` với TTL 3600 giây; `load_session()` đọc lại cùng khóa. Client gửi cùng `session_id` cho các lượt chat tiếp theo, nên bất kỳ instance nào cũng lấy được state.

Code mẫu có fallback in-memory nếu Redis không kết nối được lúc khởi động; chế độ fallback không đủ để chứng minh stateless khi scale. Trong lần thực hành này, health check xác nhận `storage=redis`, `redis_connected=true`, không chạy fallback. Redis của stack Part 5 không có persistent volume, vì vậy kết quả chia sẻ session giữa các agent không có nghĩa dữ liệu sẽ còn khi xóa container Redis.

### Exercise 5.4: Load balancing với ba instance

Người học chạy từ `05-scaling-reliability/production/`:

```bash
docker compose -p k5-day14-scaling up -d --build --pull never --scale agent=3
docker compose -p k5-day14-scaling ps
```

AI kiểm tra lại trạng thái sau khi người học hoàn tất: ba container `agent-1`, `agent-2`, `agent-3` đều Up/healthy, Redis Up/healthy và Nginx Up, publish cổng 8080. Client truy cập `POST http://localhost:8080/chat`; Nginx chuyển request đến agent trên mạng nội bộ, còn ba agent truy cập cùng Redis.

### Exercise 5.5: Test stateless

Người học chạy script có sẵn và lưu output:

```bash
set -o pipefail
python test_stateless.py 2>&1 | tee ../../reports/part5-stateless.txt
```

Kết quả thật từ [reports/part5-stateless.txt](reports/part5-stateless.txt):

```text
Session ID: 0cf39025-fea6-4046-8527-1a3a7f4e06a6
Request 1: [instance-f559b5]
Request 2: [instance-e2dfe7]
Request 3: [instance-3af60b]
Request 4: [instance-f559b5]
Request 5: [instance-e2dfe7]
Total requests: 5
Instances used: {'instance-f559b5', 'instance-3af60b', 'instance-e2dfe7'}
Total messages: 10
```

Năm request đi qua cả ba instance nhưng vẫn dùng chung một session và giữ đủ năm câu hỏi cùng năm câu trả lời. AI đọc lại `/health` và `/chat/<session_id>/history`, xác nhận Redis đang kết nối và history có 10 message; bằng chứng bổ sung tại [reports/part5-scaling-verification.json](reports/part5-scaling-verification.json).

Kết quả chứng minh session được chia sẻ giữa các instance qua Redis trong luồng request tuần tự của script. Script không tự kill instance, nên chưa chứng minh failover khi một instance chết hoặc tính đúng đắn khi nhiều request cùng ghi một session đồng thời.

## Part 6: Final Project

### Tiến độ triển khai

- Người học đã chạy baseline `--static-only`, lưu tại `reports/part6-static-initial.txt`. Bản khung lúc đó báo 0/12 tiêu chí đạt; đây là baseline trước khi thêm chức năng, không phải kết quả cuối.
- Người học đã thêm `GET /health` trong `06-lab-complete/app/main.py`. AI đọc lại code và gọi server thực tế, xác nhận ứng dụng `Production AI Agent` trả HTTP 200 với `{"status":"ok"}`. Chưa chạy bài chấm đầy đủ để kết luận tiêu chí health đã đạt toàn bộ runtime checks.
- Người học đã viết `Settings` trong `app/config.py` và liệt kê đủ biến trong `.env.example`. AI chạy lại bằng Python Linux: cấu hình hiện tại in `8000 development 10`; khi truyền `PORT=8123 ENVIRONMENT=staging RATE_LIMIT_PER_MINUTE=7`, kết quả là `8123 staging 7`. Phép thử xác nhận các biến port, environment và rate limit đọc được từ environment; chưa thay thế bài chấm đầy đủ các tiêu chí còn lại.
- Đã bổ sung logging JSON vào `app/main.py` theo yêu cầu người học: `JsonFormatter` dùng `json.dumps()`, cấu hình mức log từ `settings.log_level`, middleware ghi method/path/status/duration bằng `time.perf_counter()`. Không ghi request header, query string hoặc body vào log.
- Kiểm tra thực tế trên server tạm: `/health` 200, `/ask` với input hợp lệ 200, `/ask` với câu hỏi rỗng 422 và route không tồn tại 404. Cả bốn request đều có đúng một dòng JSON hợp lệ, status trong log khớp HTTP và duration không âm. Đã kiểm tra thêm formatter với dấu nháy, newline, tiếng Việt và exception; output vẫn là một dòng JSON hợp lệ. Giá trị marker đặt trong header và câu hỏi không xuất hiện trong log. Server tạm đã được dừng. Bằng chứng: `reports/part6-json-logging.txt` và `reports/part6-logging-check.json`. Chưa chạy bài chấm đầy đủ Part 6.

- Đã triển khai API key authentication tại `app/auth.py`, nối `Depends(verify_api_key)` vào `/ask`. Header `X-API-Key` được đọc bằng `APIKeyHeader(auto_error=False)`; thiếu, rỗng hoặc sai key trả 401. Nếu `AGENT_API_KEY` chưa được cấu hình, `/ask` vẫn từ chối thay vì cho qua; `/health` không yêu cầu key. So sánh key bằng `secrets.compare_digest()` trên bytes UTF-8.
- Kiểm tra HTTP thực tế cho auth: thiếu/sai/rỗng key và key sai có ký tự ngoài ASCII đều 401; key hợp lệ 200; key hợp lệ với câu hỏi rỗng 422. Khi cấu hình key rỗng, `/ask` trả 401 và `/health` vẫn 200. Cả 9 request đều có JSON log hợp lệ, status khớp response và không có key thử nghiệm trong log. Bằng chứng: `reports/part6-auth-check.json`, `reports/part6-auth-logging.txt`. Các server tạm đã dừng; chưa đạt đủ 12 tiêu chí Part 6.

### Kết quả hoàn thiện Part 6

Đã hoàn thiện Redis client kết nối lười, `/ready`, rate limiter sliding window atomic bằng Lua, cost guard dùng Redis và hạn dùng theo ngày UTC. API key được hash trong tên khóa rate limit; không dùng state RAM để tính quota. Cost guard reserve chi phí ước tính trước request và điều chỉnh lại sau khi mock LLM trả lời, để các worker dùng chung ngân sách; lỗi Redis trả 503, hết budget trả 402. Token và cost ở đây là mô phỏng của mock, không phải hóa đơn LLM thật.

App dùng lifespan để đóng Redis sau khi Uvicorn chờ request hoàn tất, không ghi đè signal handler của Uvicorn. Dockerfile multi-stage dùng slim và user non-root, chạy Uvicorn PID 1 với hai worker, đọc PORT từ environment; Compose có Redis AOF volume. `.dockerignore`, `.env.example`, Railway TOML và Render Blueprint đã hoàn thiện. File `.env` local có key ngẫu nhiên, nằm ngoài git và không được in trong báo cáo.

Đã chạy **bản đầy đủ** của `python check_production_ready.py` trên Ubuntu WSL2 với Docker, giữ nguyên script chấm:

```text
📋 Checklist Deliverable
✅ Dockerfile (multi-stage, < 500 MB)
✅ docker-compose.yml (agent + redis)
✅ .dockerignore
✅ Health check endpoint (GET /health)
✅ Readiness endpoint (GET /ready)
✅ API Key authentication
✅ Rate limiting
✅ Cost guard
✅ Config từ environment variables
✅ Structured logging
✅ Graceful shutdown
✅ Public URL ready (Railway / Render config)
Result: 12/12 tiêu chí đạt · 41/41 checks passed
PASS 12/12 — PRODUCTION READY!
```

Output gốc tại [reports/part6-production-ready.txt](reports/part6-production-ready.txt). Script đo image 63 MB; restart vẫn bị 429, mất Redis làm ready 503 nhưng health 200, budget nhỏ trả 402, request đang chạy khi SIGTERM vẫn trả 200 và process thoát code 0. `docker stop` thoát code 0 trong 0.7 giây. Mục "Public URL ready" trong script kiểm tra cấu hình deploy, không xác nhận agent đã online; URL public sau đó đã được kiểm tra thành công ở Part 3.

Kiểm tra thêm stack Compose thật trên cổng host 18000 (cổng 8000 đang có ứng dụng Windows sử dụng): health/ready 200, thiếu key 401, đúng key 200. Sau một request hợp lệ, gửi đồng thời 20 request qua hai worker thu được đúng 9 lần 200 và 11 lần 429, tức tổng 10 request được chấp nhận trong cửa sổ, chứng minh quota atomic dùng chung. Bằng chứng tại `reports/part6-compose-check.json`. Đã dừng các stack thử nghiệm sau khi lưu bằng chứng; Redis volume Part 6 được giữ lại.

## Part 7: Benchmark & Observability

Đã thêm Histogram đo độ dài câu hỏi ở develop, chạy bốn mức concurrency và ba mức slow rate, lưu JSON với `--out`. Eval v1 đạt 1/23, v2 ban đầu 21/23, sau sửa KB đạt 23/23 và không regression; chỉ sửa KB, giữ nguyên golden dataset. Job CI `.github/workflows/eval-quality-gate.yml` yêu cầu accuracy 100%; đã chạy thử v1 so với baseline fixed và nhận exit code 1 với 22 regression. Cần bật required check trên GitHub nếu muốn bắt buộc chặn merge.

Đã chạy stack Prometheus/Grafana/Jaeger/Locust, sửa PYTHONUSERBASE trong Dockerfile observability để user non-root tìm đúng package. Locust headless chạy 100 user/ramp-up 10 trong hai phút cho một và ba agent, lưu CSV. Promtool test rules SUCCESS. Thí nghiệm A/B kết hợp đã làm hai alert cùng firing: AgentHighErrorRate quan sát sau 102.7 giây, AgentHighLatencyP95 sau 162.7 giây (poll mỗi 5 giây). Có ảnh Grafana đang có tải, trace chậm, trace lỗi có exception và trang Alerts.

Các bảng số liệu, giải thích và log cùng trace_id nằm trong [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md). Bằng chứng JSON ở `reports/`, CSV ở `benchmark-results/`, ảnh ở `screenshots/`. Các số là từ file đo thật, không dùng số ví dụ trong đề.

## AI log

- Hỏi: Hướng dẫn chạy Part 1 và cách thực hiện Exercise 1.1–1.3.
- Nhận: Các lệnh chạy, kiểm tra API và gợi ý đọc code.
- Người học đã thực hiện: chạy agent và gọi API thành công ở bước 5; tạo bản nháp các câu trả lời Part 1.
- Hỏi tiếp: giúp hoàn thiện bước 1 (phân tích develop), bước 2 (MISSION_ANSWERS.md).
- Nhận: AI đối chiếu code và số dòng, bổ sung bảng anti-patterns, sửa phần response bị thiếu trong bản nháp bằng một lần gọi API thật, lưu bằng chứng HTTP.
- Kiểm tra do AI thực hiện: HTTP 200 và JSON có `answer`; sau SIGINT, cổng 8000 không còn lắng nghe. Chưa chạy bản production hoặc hoàn thành bảng Exercise 1.3 trong lượt này.
- Người học cần tự kiểm tra và giải thích: đối chiếu các dòng code trong bảng, hiểu hậu quả từng anti-pattern và đọc lại phần AI bổ sung trước khi nộp.
- Hỏi tiếp: giải thích lỗi 500 khi gọi bản production và hoàn thiện bảng Exercise 1.3.
- Nhận: AI xác định bản production nhận JSON body, cung cấp lệnh curl đúng và điền bảng so sánh từ code develop/production, kèm giới hạn thực tế của bản mẫu.
- Kiểm tra do AI thực hiện cho bản production: đã gọi `GET /health` và `POST /ask` với JSON body, cả hai trả 200. Người học xác nhận đã xử lý được lỗi và cần tự đọc lại bảng để giải thích từng khác biệt; chưa kiểm chứng shutdown với request đang chạy hoặc mọi dòng log là JSON hợp lệ.
- Hỏi tiếp: đọc lỗi terminal và sửa bước build Docker develop (Part 2, Exercise 2.2).
- Nhận: AI đọc log qua `docker buildx history logs`, xác định Docker Hub trả 429 khi lấy `python:3.11`; tải image Python chính thức từ `public.ecr.aws/docker/library/python:3.11`, gắn tag local `python:3.11` rồi chạy lại đúng lệnh build của đề. Bổ sung `.venv-wsl/` và `.venv-wsl-security/` vào `.dockerignore` để loại môi trường local khỏi build context.
- Kiểm tra do AI thực hiện: `docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .` hoàn tất với exit code 0 và tạo image `my-agent:develop`. Chưa thực hiện bài so sánh dung lượng với image production trong lượt sửa lỗi này.
- Hỏi tiếp: hướng dẫn build advanced, so sánh image và kiểm tra container; sau đó cung cấp output `docker images my-agent`, `/health` và `/ask`.
- Người học tự thực hiện và kiểm tra: build image advanced, đo dung lượng hai image, chạy container advanced và gọi hai endpoint; cả hai trả HTTP 200.
- Nhận: AI ghi lại số đo người học cung cấp, tính mức giảm xấp xỉ 85.6% theo DISK USAGE (86.5% theo CONTENT SIZE), bổ sung giải thích Dockerfile và hướng dẫn Exercise 2.4. Chưa ghi kết quả Compose khi người học chưa chạy.
- Hỏi tiếp: sửa lỗi Compose khi Nginx bị Docker Hub giới hạn 429 và Qdrant không tải được.
- Nhận: AI tải các image qua Amazon ECR Public/Google cache, gắn tag local và khởi động stack bằng project `k5-day14-docker` với `--pull never`; bổ sung sơ đồ, giải thích service và kết quả Exercise 2.4.
- Kiểm tra do AI thực hiện: agent/Redis/Qdrant healthy, Nginx Up; health và ask qua Nginx cổng 80 đều trả HTTP 200. Bằng chứng lưu tại `reports/part2-compose-check.txt`. Người học có thể chạy lại các lệnh curl và tự đối chiếu output.
- Hỏi tiếp: lấy output kiểm thử Part 4 develop, điền bài làm rồi hướng dẫn JWT và rate limiting.
- Nhận: AI không truy xuất được lịch sử terminal tương tác, nên xác nhận đúng ứng dụng qua OpenAPI và gọi lại ba request trên server người học đang chạy. Đã ghi Exercise 4.1 và sửa hướng dẫn trước: key sai trong bản mẫu trả 403, không phải 401.
- Kiểm tra do AI thực hiện: thiếu key 401, key sai 403, key đúng 200; lưu output tại `reports/part4-api-key-check.txt` và không lưu giá trị key. Người học cần đối chiếu hàm `verify_api_key()` để giải thích các mã HTTP; JWT và 429 chưa được kiểm tra trong lượt này.
- Hỏi tiếp: đã chạy JWT/rate limit thành công, lấy kết quả và hướng dẫn bước tiếp theo.
- Nhận: AI gọi lại server để lưu bằng chứng JWT đã che token, hoàn thiện Exercise 4.2–4.3 và giải thích cost guard Exercise 4.4 từ code mẫu; ghi rõ các giới hạn của demo và chưa kiểm tra 402 qua HTTP.
- Kiểm tra do AI thực hiện: thiếu JWT 401, login 200, vòng lặp 20 request có 10 lần 200 và 10 lần 429; đọc `/me/usage` thành công. Output lưu tại `reports/part4-jwt-rate-limit.json`. Các lần kiểm tra lại được phân biệt với kết quả lịch sử của người học.
- Hỏi tiếp: đã chạy xong kiểm tra health/readiness và thử graceful shutdown ở Part 5, lấy kết quả rồi hướng dẫn scaling.
- Người học tự thực hiện: gửi request nền, SIGTERM sau 0.5 giây và lưu response trong `reports/part5-graceful-response.txt`.
- Nhận và kiểm tra do AI thực hiện: đọc response thật 200 OK, xác nhận PID 5409 đã thoát và cổng 8000 đã trống; ghi Exercise 5.1–5.2, phân biệt kết quả quan sát được với log/exit code chưa lưu. Chưa chạy stack ba instance trong lượt này.
- Hỏi tiếp: đã chạy xong stack ba instance và test stateless, đọc kết quả và hướng dẫn phần tiếp theo.
- Người học tự thực hiện: build/chạy stack `k5-day14-scaling` với ba agent, chạy script `test_stateless.py` và lưu output.
- Nhận và kiểm tra do AI thực hiện: đọc file xác nhận năm request qua ba instance và đủ 10 message, kiểm tra lại cả ba agent healthy, Redis kết nối thật và session history còn đủ; bổ sung Exercise 5.3–5.5. Không tuyên bố đã kiểm tra kill instance vì chưa thực hiện thao tác đó.
- Hỏi tiếp: đã thêm `/health` ở Part 6, kiểm tra và hướng dẫn bước config từ environment.
- Người học tự thực hiện: chạy baseline tĩnh và thêm endpoint health vào `app/main.py`.
- Nhận: AI xác nhận `/health` 200 và cung cấp mẫu `Settings` đọc environment cùng `.env.example`; người học sẽ nhập code và chạy kiểm tra ghi đè cấu hình. Mẫu dùng `load_dotenv(override=False)` để environment truyền vào process được ưu tiên. Trong lượt hướng dẫn này AI chưa thay source config hoặc tuyên bố đã hoàn thành logging.
- Hỏi tiếp: đã viết và kiểm tra config, hướng dẫn bước logging JSON.
- Người học tự thực hiện: nhập code Settings và bổ sung các biến môi trường trong `.env.example`.
- Nhận và kiểm tra do AI thực hiện: đọc code, chạy lại cấu hình mặc định và environment override, cả hai cho đúng kết quả. AI cung cấp mẫu JsonFormatter và middleware ghi method/path/status/duration cho người học triển khai; logging chưa được xác nhận chạy ở thời điểm cung cấp hướng dẫn.
- Hỏi tiếp: thêm logging JSON và kiểm tra trực tiếp giúp người học.
- Nhận: AI sửa `app/main.py`, thêm JsonFormatter, cấu hình handler JSON và middleware log request; giữ các TODO còn lại của Part 6.
- Kiểm tra do AI thực hiện: HTTP 200/422/404 khớp log JSON; kiểm tra escaping Unicode/dấu nháy/newline/exception và không ghi nội dung header/câu hỏi. Kết quả lưu trong hai file report logging; người học cần đọc lại formatter và middleware để giải thích cách hoạt động. Đây là thay đổi code Part 6 do AI hỗ trợ, không phải code người học tự nhập.
- Hỏi tiếp: tiếp tục triển khai API key authentication cho Part 6.
- Nhận: AI hoàn thiện `app/auth.py` và thêm dependency vào `/ask`, dùng key từ environment và từ chối khi chưa cấu hình key.
- Kiểm tra do AI thực hiện: 9 request HTTP qua hai cấu hình có/không có key; mã 401/200/422 đúng, health public và log không chứa key. Báo cáo lưu tại `reports/part6-auth-check.json`; người học cần đọc lại dependency và hiểu vì sao `auto_error=False` giúp chủ động trả 401.
- Hỏi tiếp: hoàn thiện toàn bộ phần còn lại, báo các bước phải thao tác thủ công.
- Nhận: AI triển khai các TODO còn lại Part 6, tạo cấu hình Docker/Compose/Railway/Render, thêm metric Part 7 và job eval CI; chạy benchmark, eval, sửa KB, chạy stack observability, Locust scaling và thí nghiệm alert, chụp ảnh trình duyệt thật và viết báo cáo từ bằng chứng.
- Kiểm tra do AI thực hiện: script chấm gốc PASS 12/12 (41/41); golden dataset và script chấm giữ nguyên. Eval fixed 23/23; có CSV Locust 1/3 instance, promtool SUCCESS, hai alert đồng thời firing và trace_id khớp log. Code và báo cáo ở các phần này do AI hỗ trợ thực hiện, người học cần đọc, chạy lại và giải thích trước khi nộp.
- Phần người học còn phải hoàn tất trên tài khoản: đăng nhập Railway CLI, deploy agent + Redis, kiểm public URL và lưu ba ảnh cloud, bảo đảm repo Public/tên đúng, commit/push và nộp link LMS. Chưa tuyên bố có public URL khi CLI còn Unauthorized.
- Audit cuối: đủ 20 artifact local bắt buộc được kiểm tra, không có API key local trong file có thể commit, nội dung script chấm/dataset khớp HEAD sau chuẩn hóa CRLF/LF. Thêm `.gitattributes` để Git Windows/WSL không tạo thay đổi giả do xuống dòng. Các thao tác cloud chưa thể chạy khi CLI chưa xác thực; hướng dẫn thủ công tập trung trong `NEXT_STEPS.md` và `DEPLOYMENT.md`.

- Cập nhật deploy cloud: người học hoàn tất Railway CLI login. AI dùng lại project/service có sẵn, thêm Redis, đặt secret qua stdin và Redis reference, cấu hình đúng root Part 6, upload sạch từ filesystem Linux, sửa domain target port 8080 rồi kiểm bốn endpoint HTTPS public thành công. Code/key không được công khai trong log; secret cloud lưu trong file env bị gitignore. Người học chụp dashboard đã đăng nhập; AI tạo ảnh public health và kết quả kiểm tra thật.

- Cập nhật bằng chứng dashboard: người học chụp và gửi ảnh Railway; AI lấy đúng ảnh từ clipboard, kiểm tra agent và Redis Online rồi lưu nguyên ảnh thành screenshots/dashboard.png, không tạo hoặc sửa nội dung ảnh.

- Demo bổ sung theo yêu cầu người học: AI tạo giao diện tiếng Việt và gateway Python standard library trong `demo/`, chỉ bind loopback và giữ API key cloud ở server; các nút hỏi đáp, thiếu key và thử quota gọi Railway thật. Biểu đồ, bảng benchmark và ảnh observability đọc bằng chứng đã lưu, ghi rõ không phải metric Railway trực tiếp và LLM là mock. Không sửa script chấm hoặc golden dataset.
- Kiểm tra demo do AI thực hiện: 5 integration test đạt với upstream giả lập, kiểm forwarding key/missing key, chặn cross-origin/Host khác, giới hạn burst và không follow redirect. Edge desktop 1440×1150 và mobile 390×844 không có lỗi JavaScript/tràn ngang. Health/ready 200, ask có key 200, thiếu key 401; burst thực tế 12 request nhận 8×200 và 4×429. Lưu `reports/demo-verification.json` và hai ảnh demo; người học cần tự trình bày và giải thích quota dùng chung cùng sự khác nhau giữa mock/LLM thật và benchmark local/cloud.
