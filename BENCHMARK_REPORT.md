# Benchmark & Observability Report — Day 14

**Họ tên:** Nguyen Van Tuan — 2A202604121  
**Ngày chạy:** 26/11/2026 (GMT+7)  
**Môi trường:** Windows + Ubuntu WSL2, Python 3.11.18, Docker Desktop 4.89.0. Docker có 16 vCPU và khoảng 7.6 GiB RAM. Mỗi agent observability bị giới hạn 0.5 CPU/256 MB. Client và server cùng máy, số liệu này chỉ mô tả môi trường lab.

## 1. SLO của agent

| SLI | SLO | Lý do |
|---|---|---|
| p95 latency /ask | ≤ 500 ms | Ngưỡng của load_test.py; theo dõi trải nghiệm nhóm request chậm. |
| Error rate /ask | ≤ 2% | Cho phép mức lỗi giả lập mặc định khoảng 1%, nhưng phát hiện suy giảm. |
| Accuracy golden dataset | 100%, không regression | Mục tiêu cuối Exercise 7.3 là 23/23 câu. CI dùng ngưỡng 1.0. |

## 2. Benchmark hiệu năng local

### 2.1 Concurrency và latency

Mỗi lượt gửi 300 request tới v2, mặc định `MOCK_ERROR_RATE=0.01`, `MOCK_SLOW_RATE=0.03`. Số lấy từ `reports/load_v2_c*.json`; exit code 1 khi SLO fail vẫn giữ file report.

| Concurrency | RPS | p50 ms | p95 ms | p99 ms | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.09 | 202.4 | 237.6 | 1701.3 | 1.00% | PASS |
| 10 | 37.81 | 195.0 | 231.0 | 1698.5 | 1.33% | PASS |
| 50 | 81.57 | 314.1 | 473.9 | 1782.0 | 1.33% | PASS |
| 100 | 51.28 | 533.1 | 3453.4 | 4046.3 | 1.33% | FAIL |

RPS không tăng tuyến tính. Ở concurrency 100, throughput còn thấp hơn mức 50 và p95 vượt xa ngưỡng. Client, event loop, xử lý HTTP/metrics/log và tài nguyên chung của WSL đều có thể tạo hàng đợi. Kết quả này chưa cô lập một nút thắt duy nhất; không suy ra công suất production từ một lượt đo trên laptop.

### 2.2 Tail latency

Cùng 300 request, concurrency 20, restart v2 cho từng cấu hình:

| MOCK_SLOW_RATE | avg ms | p95 ms | p99 ms |
|---|---|---|---|
| 0 | 214.7 | 258.1 | 272.1 |
| 0.03 | 232.2 | 256.6 | 1684.5 |
| 0.1 | 382.8 | 1707.5 | 1750.6 |

Ở tỉ lệ slow 3%, p99 nhảy mạnh trong khi p95 gần mức không slow; khi slow đạt 10%, p95 cũng nằm trong nhóm chậm. Average làm mờ ảnh hưởng lên nhóm người dùng chờ lâu. Mỗi lượt chỉ có 300 request và mock dùng ngẫu nhiên, nên cần nhiều lượt trên môi trường kiểm soát trước khi kết luận ổn định.

### 2.3 Instrumentation và cardinality

Đã thêm Histogram `agent_question_length_chars`, observe số ký tự câu hỏi trong endpoint develop. Bằng chứng metric tại `reports/question-length-metrics.txt`. Histogram gom giá trị vào bucket; không dùng độ dài, câu hỏi hoặc user_id làm label để tránh bùng nổ time series. Counter: `http_requests_total`; Gauge: `agent_in_flight_requests`; Histogram: `http_request_duration_seconds`. Route label dùng template hoặc `unmatched` để tránh mỗi URL bot quét tạo một series riêng.

## 3. Benchmark chất lượng

Eval tắt lỗi và slow ngẫu nhiên (`MOCK_ERROR_RATE=0`, `MOCK_SLOW_RATE=0`) để kiểm tra chất lượng KB có thể lặp lại. Không dùng 23 mẫu eval để kết luận latency/SLO. Giữ nguyên golden_dataset.jsonl và script chấm; chỉ bổ sung KB ở cả develop và production, restart v2 rồi eval lại.

| Chỉ số | v1 | v2 ban đầu | v2 sau sửa KB |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.4 | 109.3 | 113.6 |
| Tổng cost USD | 0.000408 | 0.000764 | 0.00079 |
| Cost / câu đúng USD | 0.00040815 | 3.639e-05 | 3.436e-05 |
| Quality gate | FAIL | PASS | PASS |

| ID sai ban đầu | Keyword thiếu | Cách sửa |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Bổ sung tài liệu JWT/API key, chữ ký và thời hạn token. |
| scaling-03 | cpu, memory, custom metrics | Bổ sung tài liệu HPA và các chỉ số CPU, memory, custom metrics. |

V2 dùng retrieval nên thêm context và token, tổng chi phí cao hơn v1 nhưng cost/câu đúng thấp hơn nhiều. Sau sửa KB, 23/23 câu đạt và không regression so với v2 baseline. Chạy v1 đối chiếu v2-fixed tạo 22 regression và exit code 1, lưu tại `reports/eval_v1_regression.json`. Job `.github/workflows/eval-quality-gate.yml` chạy eval và fail khi accuracy <100%; để chặn merge trên GitHub còn cần bật required status check trong branch protection.

## 4. Observability stack

### 4.1 Screenshot và kiểm tra

- [x] [Grafana khi có tải](screenshots/grafana-dashboard.png)
- [x] [Jaeger trace chậm](screenshots/jaeger-slow-trace.png)
- [x] [Jaeger trace lỗi, có exception](screenshots/jaeger-error-trace.png)
- [x] [Prometheus: hai alert cùng firing](screenshots/prometheus-alert-firing.png)

Ảnh là chụp trình duyệt thật từ stack chạy local. Promtool test rules báo SUCCESS, lưu tại `reports/promtool-rules.txt`. Nginx chặn public `/metrics` với HTTP 404; Prometheus scrape trực tiếp agent trong Docker network. Datasource và dashboard được provision từ file có sẵn.

Ảnh Grafana được chụp trong lượt một instance, khi p95 trên panel là 697.16 ms. Snapshot API khác được lưu trong **thí nghiệm lỗi/chậm** tại `reports/observability-metrics-snapshot.json`: traffic 15.58 req/s, error rate 19.49%, p95 1894.46 ms, average 577.33 ms. Các cửa sổ thời gian khác nhau nên không coi chúng là cùng một phép đo với ảnh Grafana hoặc bảng Locust.

Nginx phân phối request giữa các container; bằng chứng target và lưu lượng theo instance ở `reports/prometheus-targets-scale-3.json` và snapshot metrics. Input/output token phụ thuộc câu hỏi và context retrieval; không mặc định input luôn lớn hơn output, cần đọc giá trị metric đo được. Khi scale ba instance, Prometheus và Nginx cập nhật qua Docker DNS.

### 4.2 Alerts và fault injection

Lượt này áp dụng **A và B cùng lúc**, giữ Locust headless 30 user/ramp-up 5. Thời gian tính từ lúc ghi cấu hình mới trước lệnh Compose, gồm thời gian restart service, scrape/evaluation và cửa sổ rule. Poll API mỗi 5 giây nên đây là thời điểm quan sát đầu tiên, không phải độ chính xác dưới một giây.

| Thí nghiệm | Thay đổi | Alert | Đổi config → quan sát firing | Panel |
|---|---|---|---|---|
| A | MOCK_ERROR_RATE=0.2 | AgentHighErrorRate | 102.7 giây | Error rate |
| B | MOCK_SLOW_RATE=0.3 | AgentHighLatencyP95 | 162.7 giây | Latency p95 |
| C | Không đổi sang model large trong lượt này | Không đo riêng | Không áp dụng | Cost |
| D | Không pause instance trong lượt này | Không đo riêng | Không áp dụng | Instances up |
| E | Chạy eval v1 so với baseline v2-fixed | Quality gate fail, 22 regression | Không phải thí nghiệm hạ tầng | Eval report |

`LLMCostBurnRateHigh` cũng firing do tải baseline đã làm tốc độ chi phí >2 USD/giờ; nó đã active trước A/B, nên không dùng mốc đó làm thời gian phản ứng của thí nghiệm C. A vượt error rate 5% với `for:1m`; B vượt p95 1 giây với `for:2m`. SLO của benchmark chặt hơn ngưỡng alert. `pending` cho biết điều kiện đúng nhưng chưa đủ thời gian `for`; spike ngắn không nhất thiết firing.

Metrics hạ tầng có thể vẫn tốt dù v1 trả lời sai. Cần eval cố định và quality gate, cùng theo dõi phản hồi/chất lượng thực tế; không thể dùng dashboard latency thay cho accuracy. Với thí nghiệm D nếu thực hiện thêm, pause giữ target trong DNS để Prometheus thấy down; stop có thể làm target biến mất khỏi discovery. Lỗi 504 tại Nginx không nhất thiết xuất hiện trong metric app, nên cần metric ở proxy hoặc synthetic monitoring.

Sau thí nghiệm, cấu hình `.env` đã được trả về mặc định. Bằng chứng alert đầy đủ tại `reports/observability-alerts.json`.

### 4.3 Trace và log tương ứng

Trong tập trace tìm được khi benchmark, chọn một trace chậm có:

- Trace ID: `29c6dac1905ae98cdaf95c0336c3952d`.
- Tổng thời gian: 1719.993 ms.
- Span chậm nhất trong pipeline: `chat mock-llm-small` = 1702.0 ms, chiếm 98.95% tổng thời gian; điểm chậm nằm ở bước mock LLM.
- Dòng log cùng trace_id:

```json
{"ts": "2026-11-26T10:04:50.235753+00:00", "level": "INFO", "service": "observable-agent", "instance": "989b4b130385", "event": "llm_call", "trace_id": "29c6dac1905ae98cdaf95c0336c3952d", "span_id": "40cac5ab87208635", "request_id": "65faf1d1db56", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 73, "output_tokens": 35, "cost_usd": 3.2e-05, "llm_ms": 1685.4}
```

Trace lỗi `833e22b54da475adaacc33f79f1f8385` trả 503, tổng 119.445 ms; span LLM có exception `Upstream LLM error: 503 Service Unavailable (mock)`. Các file `reports/jaeger-slow-trace.json`, `jaeger-error-trace.json`, `trace-log-correlation.json` chứa dữ liệu và log thật. Jaeger 2.23 dùng query API `/api/v3`; thời gian span lấy từ timestamp nanosecond của trace, có thể khác trường llm_ms do app tự đo.

## 5. Benchmark scaling bằng Locust

Mỗi lượt 100 user, ramp-up 10 user/s, chạy 2 phút, output CSV headless. Bảng dùng **hàng POST /ask** trong `benchmark-results/scale_1_stats.csv` và `scale_3_stats.csv`; không trộn với hàng Aggregated có `/health`.

| Instance | RPS | p50 ms | p95 ms | p99 ms | Failures / requests |
|---|---|---|---|---|---|
| 1 | 59.45 | 190 | 520 | 1700 | 67/7096 (0.94%) |
| 3 | 59.80 | 190 | 220 | 1700 | 73/7131 (1.02%) |

RPS gần nhau vì số user cố định và mỗi user nghỉ 0.5–2 giây; tăng server không làm tải đầu vào tăng vô hạn. p95 giảm từ 520 xuống 220 ms trong hai lượt này, còn p99 vẫn 1700 ms do tail latency do mock LLM tạo ra. Tách ảnh hưởng tài nguyên instance khỏi upstream cần thêm nhiều lượt đo. Locust exit code 1 do có lỗi mock 503, không đồng nghĩa CSV chưa ghi; giữ cả failures CSV để kiểm tra.

## 6. Kết luận

1. Đo percentile và error rate cùng throughput; average không đại diện cho nhóm request chậm.
2. Dùng golden dataset để phát hiện regression; tốc độ tốt không chứng minh câu trả lời đúng.
3. Kết nối metrics → trace → log qua trace_id để xác định bước chậm/lỗi; test alert như code.

Nếu vận hành thật, cần thêm metric lỗi/latency của Nginx và LLM provider, queue depth, token/cost theo model với label hữu hạn, synthetic check bên ngoài và cơ chế đánh giá chất lượng. Cần nhiều lần đo độc lập trước khi dùng số của lab để quyết định năng lực hạ tầng.

Các số liệu trên lấy từ JSON/CSV trong repo. Phần chạy tự động, bổ sung code và viết báo cáo có AI hỗ trợ, ghi trong AI log của MISSION_ANSWERS.md.
