const $ = id => document.getElementById(id);
const controls = ['send', 'test-auth', 'test-rate', 'refresh'];
let busy = false;
function log(label, result) {
  document.querySelector('#journal .empty')?.remove();
  const row = document.createElement('tr');
  const message = result.body?.detail || (result.status === 200 ? 'Thành công' : 'Kiểm tra response');
  [new Date().toLocaleTimeString('vi-VN'), label, String(result.status), `${result.duration_ms} ms`, String(message)].forEach((text, i) => {
    const td = document.createElement('td');
    if (i === 2) { const badge = document.createElement('span'); badge.className = `http ${result.status >= 400 ? 'error' : ''}`; badge.textContent = text; td.append(badge); }
    else td.textContent = text;
    row.append(td);
  });
  $('journal').prepend(row);
  while ($('journal').children.length > 60) $('journal').lastElementChild.remove();
}
async function exclusive(action) {
  if (busy) return;
  busy = true;
  controls.forEach(id => $(id).disabled = true);
  document.body.setAttribute('aria-busy', 'true');
  try { await action(); }
  catch (e) { $('answer').textContent = e.message; $('answer-badge').textContent = 'LỖI KẾT NỐI'; }
  finally { busy = false; controls.forEach(id => $(id).disabled = false); document.body.removeAttribute('aria-busy'); }
}
async function api(path, body) {
  const options = body ? {method:'POST', headers:{'Content-Type':'application/json','X-Demo-Request':'1'}, body:JSON.stringify(body)} : {};
  const response = await fetch(path, {...options, signal:AbortSignal.timeout(170000)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.detail || `HTTP ${response.status}`);
  return result;
}
async function status() {
  $('system-status').textContent = 'Đang kiểm tra…';
  const data = await api('/api/status');
  const healthy = data.checks.every(r => r.status === 200);
  $('system-dot').className = `dot ${healthy ? 'ok' : 'bad'}`;
  $('system-status').textContent = healthy ? 'Agent + Redis sẵn sàng' : 'Hệ thống cần kiểm tra';
  $('checked-at').textContent = `Kiểm tra lúc ${new Date().toLocaleTimeString('vi-VN')}`;
  $('target').textContent = data.target;
  data.checks.forEach(r => log(`GET ${r.path}`, r));
  if (!data.key_configured) { $('answer').textContent = 'Server demo chưa có API key. Xem demo/README.md để cấu hình.'; }
}
$('refresh').onclick = () => exclusive(status);
async function run(path, label) {
  $('answer-badge').textContent = 'ĐANG GỬI…';
  $('answer').textContent = path === '/api/burst' ? 'Đang gửi tối đa 12 request tới Railway. Kết quả sẽ hiển thị khi lượt thử hoàn tất…' : 'Đang chờ API Railway phản hồi…';
  $('usage').textContent = '';
  const data = await api(path, {question:$('question').value.trim() || 'Hello'});
  data.results.forEach(r => log(label, r));
  const last = data.results.at(-1);
  $('answer-badge').textContent = `HTTP ${last.status} · ${last.duration_ms} ms`;
  if (path === '/api/burst') {
    const counts = {};
    data.results.forEach(r => counts[r.status] = (counts[r.status] || 0) + 1);
    $('answer').textContent = `Đã gửi ${data.results.length} request: ${Object.entries(counts).map(([s,n]) => `${n} × HTTP ${s}`).join(', ')}.\n` + (counts[429] ? 'Redis đã chặn các request vượt quota bằng HTTP 429.' : 'Chưa quan sát HTTP 429 trong lượt này. Kết quả phụ thuộc quota hiện tại và thời gian gửi; xem nhật ký thực tế.');
  } else $('answer').textContent = last.body.answer || last.body.detail || JSON.stringify(last.body);
  if (last.retry_after) $('usage').textContent = `Retry-After: ${last.retry_after} giây (giá trị từ API).`;
  if (last.body.usage) {
    const u = last.body.usage;
    $('usage').textContent = `Input: ${u.input_tokens} tokens · Output: ${u.output_tokens} tokens · Chi phí mock ước tính: $${Number(u.cost_usd).toFixed(7)}`;
  }
}
$('ask-form').onsubmit = e => { e.preventDefault(); exclusive(() => run('/api/ask', 'POST /ask · có key')); };
$('test-auth').onclick = () => exclusive(() => run('/api/unauthorized', 'POST /ask · thiếu key'));
$('test-rate').onclick = () => exclusive(() => run('/api/burst', 'POST /ask · thử quota'));
$('clear').onclick = () => { $('journal').replaceChildren(); };
async function loadEvidence() {
  const data = await api('/api/evidence');
  $('eval-result').textContent = `${data.eval.passed}/${data.eval.total}`;
  $('rps-result').textContent = data.loads[2].rps;
  $('p95-result').textContent = `${data.loads[1].latency_ms.p95} ms`;
  const max = Math.max(...data.loads.map(r => r.latency_ms.p95)) * 1.08;
  data.loads.forEach(r => {
    const row = document.createElement('tr');
    [r.concurrency, r.rps, `${r.latency_ms.p50} ms`, `${r.latency_ms.p95} ms`, `${(r.error_rate*100).toFixed(2)}%`, r.slo.passed ? 'PASS' : 'FAIL'].forEach(value => { const td = document.createElement('td'); td.textContent = value; row.append(td); });
    $('benchmark-table').append(row);
    const bar = document.createElement('div'); bar.className = 'bar-row';
    const label = document.createElement('span'); label.textContent = `C${r.concurrency}`;
    const track = document.createElement('div'); track.className = 'bar-track';
    const fill = document.createElement('div'); fill.className = `bar-fill ${r.latency_ms.p95 > 500 ? 'fail' : ''}`; fill.style.width = `${r.latency_ms.p95/max*100}%`;
    const marker = document.createElement('div'); marker.className = 'slo-marker'; marker.style.left = `${500/max*100}%`;
    const value = document.createElement('span'); value.textContent = `${r.latency_ms.p95} ms`;
    track.append(fill,marker); bar.append(label,track,value); $('chart').append(bar);
  });
}
loadEvidence().catch(e => { $('chart').textContent = `Không đọc được báo cáo: ${e.message}`; });
exclusive(status);
