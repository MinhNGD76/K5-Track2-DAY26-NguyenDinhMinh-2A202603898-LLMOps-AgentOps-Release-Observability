# Báo cáo cá nhân · Day26 Release Gate

## 1. Thông tin

- Họ tên: Nguyễn Đình Minh
- MSSV: `2A202603898`
- Link repository: https://github.com/MinhNGD76/K5-Track2-DAY26-NguyenDinhMinh-2A202603898-LLMOps-AgentOps-Release-Observability
- Dataset: `ds-cb215bda40`
- Hệ điều hành: Windows
- Python: môi trường dự án `.venv`
- Trạng thái kiểm tra cuối:
  - Suite toàn repo được chạy lại trước nộp.
  - `python src/run.py status`: `production -> v2 sha256:153bcced19568d10`.

## 2. CP1 — Trace agent ADK

Đã hoàn thành TODO 2–7 trong `src/part1_adk_tracing.py`:

- Bật `GoogleADKInstrumentor`.
- Đăng ký agent `hello_agent` dùng tool `say_hello`.
- Đặt trace `hello-agent-request`, hai tag `google-adk`, `cookbook` và metadata `example = named-trace`.
- Tạo pipeline `researcher -> writer`, lưu kết quả researcher bằng key `research_findings`.
- Tạo trace id trước bằng `langfuse.create_trace_id()` rồi gắn score `user-feedback = 1`, kiểu `NUMERIC`, comment `The answer was helpful.`.

Bằng chứng ảnh đã lưu:

- [Trace Example 1 — span tool](../../submission/evidence/cp1-trace-example1.png)
- [Trace hello-agent-request — tên, tag, metadata](../../submission/evidence/cp1-trace-named.png)
- [Trace pipeline — từng agent và token](../../submission/evidence/cp1-trace-pipeline.png)
- [Trace adk-request — score](../../submission/evidence/cp1-trace-score.png)

Ngoài ra repository còn lưu ảnh tổng hợp các trace tên tại [cp1-trace-names.jpg](../../submission/evidence/cp1-trace-names.jpg).

Ví dụ 2 phải dùng `run_async()` thay vì `run()` vì API bất đồng bộ của Google ADK mới cho runner, propagate context và `propagate_attributes()` thiết lập tên/tag/metadata vào span đang hoạt động, sau đó flush trace đầy đủ. `run()` không chạy đúng luồng async/instrumentation của example này nên không gắn đủ thuộc tính trace.

## 3. CP2 — Release unit và baseline

### Digest và registry

`compute_digest()` đã được cài để lấy các trường trong `PINNED_FIELDS`, chuẩn hóa JSON theo `sort_keys=True`, `ensure_ascii=False`, `separators=(",", ":")` rồi băm SHA-256 và lấy 16 ký tự hex đầu.

- Digest v1: `sha256:417e8368e80dc27a`
- Phiên bản Langfuse: `v1-417e8368`
- Registry: [release/registry.json](../../release/registry.json)
- Nhãn production: version `1`

Các trường nằm trong digest gồm các trường được định nghĩa là pinned trong bundle, tiêu biểu là `name`, `model`, `params`, `prompt`, `tools` và các field cấu hình ảnh hưởng trực tiếp đến hành vi. Mô tả, commit message hoặc metadata không thay đổi execution behavior có thể không nằm trong digest nếu không thuộc `PINNED_FIELDS`; digest vì vậy định danh bản cấu hình thực thi thay vì toàn bộ nội dung tệp YAML.

### Metric baseline v1

Báo cáo đầy đủ: [eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json)

| Metric | Giá trị |
|---|---:|
| Số ticket / đã chấm | 20 / 20 |
| Judge coverage | 1.00 |
| JSON valid | 1.00 |
| Category accuracy | 0.95 |
| Priority accuracy | 0.60 |
| Escalate accuracy | 0.65 |
| Score tổng | 0.733333 |
| Tool error | 0.00 |
| p95 latency | 1084.5 ms |
| Cost/item | 0.000064 USD |

Field yếu nhất là `priority` với độ chính xác `60%`, thấp hơn `escalate` `65%`. Hai trace minh họa:

- Ticket `T002`, trace `b5063098f44c07897ad7a54b6a8e086a`: v1 dự đoán sai địa chỉ/P3/escalate false, trong khi metric trong report ghi trường `priority` sai và `escalate` đúng. Trace cho thấy output P3 không phù hợp với trường hợp sai địa chỉ đang giữ hàng.
- Ticket `T005`, trace `9b7000c172c412f524d5a81b61c8542c`: v1 dự đoán giao trễ/P3/escalate false, trong khi `priority` sai. Đây là ví dụ giao trễ 5 ngày cần luật priority rõ ràng.

Thêm ảnh Langfuse lọc theo version: [cp2-langfuse-filter-v1.png](../../submission/evidence/cp2-langfuse-filter-v1.png).

### Tính bất biến của release unit

Sau khi đăng ký v1, tôi sửa `temperature` trong `release/bundles/v1.yaml` từ `0.2` sang `0.3`, sau đó chạy `status` và `eval --label production`.

- Git diff chỉ ra v1 đã thay đổi.
- Digest mới là `sha256:f749318531a3be89`, không khớp digest trong registry `sha256:417e8368e80dc27a`.
- Eval bị chặn và yêu cầu hoàn tác thay đổi hoặc tạo bundle mới.

Log: [cp2-edit-v1-error.txt](../../submission/evidence/cp2-edit-v1-error.txt)

Điều này là đúng: version và digest đại diện cho một release unit đã đăng ký. Nếu cho phép sửa file tại chỗ, nhãn `production` không còn xác định được chính xác thứ đang chạy; cùng một version có thể khác nội dung giữa máy chạy, registry và coach chạy lại.

## 4. CP3 — Eval gate

Đã cài `decide()` để:

- Trả `INCONCLUSIVE` nếu thiếu metric, dưới `min_samples`, judge coverage thấp hoặc không tính được tỉ lệ baseline.
- Tính đủ 5 check nếu bằng chứng đủ.
- Trả `FAIL` nếu ít nhất một check hỏng.
- Trả `PASS` chỉ khi tất cả check đạt.

### Lần INCONCLUSIVE

Lệnh:

```powershell
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
```

Kết quả: `INCONCLUSIVE`, candidate chỉ có `n=10 < min_samples=15`, dù các metric có thể tính được.

Log: [cp3-gate-inconclusive.txt](../../submission/evidence/cp3-gate-inconclusive.txt)

### Bundle scratch với temperature thay đổi

Đã tạo [scratch/v1-temp.yaml](../../scratch/v1-temp.yaml) bằng cách tăng `temperature` của bản v1 từ `0.2` lên `0.9`. Report: [eval-v1-temp-a20cae0b.json](../../submission/reports/eval-v1-temp-a20cae0b.json)

Lệnh:

```powershell
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json
```

Kết quả: `FAIL`.

| Check | Kết quả |
|---|---|
| JSON valid | 1.00 >= 0.95, đạt |
| Tool error | 0.00 <= 0.05, đạt |
| Score drop | 0.1500 <= 0.02, hỏng |
| p95 latency ratio | 1.00 <= 1.30, đạt |
| Cost ratio | 1.00 <= 2.00, đạt |

Log: [cp3-gate-scratch.txt](../../submission/evidence/cp3-gate-scratch.txt)

`INCONCLUSIVE` khác `FAIL`: INCONCLUSIVE nghĩa là không đủ bằng chứng để kết luận candidate có đạt hay không; FAIL nghĩa đủ bằng chứng và ít nhất một check không đạt. INCONCLUSIVE không được coi là PASS vì gate không thỏa mãn điều kiện evidence.

Gate so `score_drop` của candidate với baseline, không so với một ngưỡng score tuyệt đối, vì policy cần phát hiện regression của chính hệ thống đang production. Nếu chỉ dùng ngưỡng tuyệt đối, một bundle dưới baseline nhưng vẫn trên ngưỡng có thể bị bỏ qua.

## 5. CP4 — Candidate và phát hành

### Candidate v2

Đã tạo [release/bundles/v2.yaml](../../release/bundles/v2.yaml) nhằm sửa điểm yếu `priority` và `escalate` của v1 bằng cách thêm:

- Luật P1/P2/P3 tường minh.
- Luật escalate dựa trên priority.
- Ví dụ mapping rõ ràng.

Candidate vẫn dùng model `logix-mini`, giữ temperature `0.2` và công cụ `lookup_order`.

Lần chạy judge timeout `0.3` đã tạo audit `paused`:

```powershell
python src/run.py release --candidate release/bundles/v2.yaml --judge-timeout 0.3
```

- Release id: `rel-1b6caf67f5`
- Gate: `INCONCLUSIVE`
- Action: `paused`
- Production sau lần chạy: vẫn là v2 chưa được xếp production.

Lần release đủ bằng chứng đã PASS và promoted:

- Release id: `rel-624899336d`
- Candidate digest: `sha256:153bcced19568d10`
- Baseline digest v1: `sha256:417e8368e80dc27a`
- Action: `promoted`
- Production: version `2`

### Metric v1 → v2

| Metric | v1 | v2 | Thay đổi |
|---|---:|---:|---:|
| Score | 73.33% | 96.67% | +23.34 điểm phần trăm |
| Category accuracy | 95% | 100% | +5 điểm phần trăm |
| Priority accuracy | 60% | 100% | +40 điểm phần trăm |
| Escalate accuracy | 65% | 90% | +25 điểm phần trăm |
| p95 latency | 1084.5 ms | 1159.3 ms | +74.8 ms |
| Cost/item | $0.000064 | $0.000092 | +$0.000028/item |

Độ trễ tăng `6.90%`, vẫn dưới giới hạn `1.3×` của policy. Cost tăng `43.75%`, vẫn dưới giới hạn `2.0×`. Score tăng và không có tool error, vì vậy v2 PASS gate.

Report trước/sau:

- [Baseline promote v1](../../submission/reports/rel-624899336d-baseline.json)
- [Candidate promote v2](../../submission/reports/rel-624899336d-candidate.json)
- [Gate promote v2](../../submission/reports/rel-624899336d-gate.json)
- [Eval v2 thường](../../submission/reports/eval-v2-normal.json)

Bằng chứng phát hành:

- [PR check xanh](../../submission/evidence/cp4-pr-green.png)
- [So trace v1 và v2](../../submission/evidence/cp4-trace-v1-vs-v2.jpg)
- [Registry sau promote](../../release/registry.json)
- [Audit paused/promoted](../../release/audit_log.jsonl)

## 6. CP5 — Báo cáo sự cố hotfix

### Timeline

| Thời điểm UTC (2026-12-12) | Sự kiện | Release / bundle | Kết quả |
|---|---|---|---|
| 11:04:34 | Hotfix v3 được sinh và candidate được eval | `v3-hotfix`, digest `43b7c8d7` | `FAIL`, hai check hỏng |
| 11:04:35 | Release candidate được xử lý | `rel-e2725a8e2f` | `blocked`, production vẫn v2 |
| 11:04:57 | Sales yêu cầu override khẩn | `rel-0016d54294`, ticket `INC-26001` | `override-promoted`, production chuyển sang v3 |
| 11:05:04 | Eval production sau override quan sát v3 | v3/digest `43b7c8d7` | 20/20 output bị cắt |
| 11:05:11 | Rollback thực hiện | `rel-ea307cc6cd`, ticket `INC-26002` | `rolled-back`, production về v2 |

### Hotfix và nguyên nhân gốc

Diff giữa v2 và v3 chỉ thay một trường pinned:

```text
params.max_tokens: 256 -> 40
```

Không thay model, prompt hoặc tool schema. Tuy nhiên, giới hạn 40 token làm output JSON bị cắt ở mọi ticket.

Kết quả gate [rel-e2725a8e2f-gate.json](../../submission/reports/rel-e2725a8e2f-gate.json):

- `json_valid_rate`: `0.0 < 0.95`, hỏng.
- `score_drop`: `0.966667 > 0.02`, hỏng.
- `tool_error_rate`: `0.0`, đạt.
- p95 ratio: `0.8913`, đạt.
- Cost ratio: `0.8587`, đạt.

Hai trace minh họa:

- T002: [trace `2b613d7112ca5be308ee16983791ad94`](../../submission/evidence/cp5-trace-hotfix-1.jpg), output bị cắt sau `...ghi sai số nh`, `finish_reason = length`, `json_valid = false`.
- T005: [trace `959dbf99fd36561f7700b1759c41813d`](../../submission/evidence/cp5-trace-hotfix-2.jpg), output bị cắt sau `...vẫn mi`, `finish_reason = length`, `json_valid = false`.

Báo cáo candidate đầy đủ: [eval-v3-hotfix-43b7c8d7.json](../../submission/reports/eval-v3-hotfix-43b7c8d7.json)

Sau override, eval production lại thấy:

- JSON valid: `0%`
- Category/priority/escalate: `0%`
- Score: `0%`
- p95: `1033.3 ms`
- Cost: `$0.000079/item`
- Tất cả 20 output đều `finish_reason = length`

Log quan sát production: [eval-v3-hotfix-43b7c8d7.json](../../submission/reports/eval-v3-hotfix-43b7c8d7.json)

Bằng chứng hotfix:

- [PR check đỏ](../../submission/evidence/cp5-pr-red.png)
- [CI gate v3 đỏ](../../submission/evidence/cp5-ci-v3-hotfix.txt)
- [Langfuse production v3](../../submission/evidence/cp5-langfuse-production-v3.jpg)
- [Registry](../../release/registry.json)
- [Audit đầy đủ](../../release/audit_log.jsonl)

### Ngưỡng tuyệt đối

Nếu policy chỉ dùng ngưỡng tuyệt đối thì lỗi này vẫn bị bắt: policy yêu cầu `json_valid_rate >= 0.95`, trong khi v3 đạt `0.0`. Thêm score tuyệt đối thấp cũng sẽ bị bắt, nhưng trong policy hiện tại hotfix bị phát hiện rõ qua score drop `0.966667` so với baseline và JSON valid.

### Override và rollback

Override đã sử dụng:

- Name: `emergency-promotion-v1`
- Reason: `Sales yêu cầu phát hành khẩn tối nay để giảm chi phí output; chấp nhận rủi ro, sẽ rollback nếu regression`
- Ticket: `INC-26001`

Override nên chỉ được phép cho role được phê duyệt, có reason/ticket bắt buộc, thời hạn ngắn, sản phẩm đã bị gate chặn cần ghi audit, có người giám sát production và điều kiện rollback tự động. Không nên cho phép dùng override lặp lại hoặc không có post-release verification.

Rollback mất `14 giây` từ lúc ghi override-promoted (`11:04:57`) đến lúc ghi rolled-back (`11:05:11`). Vì rollback chỉ chuyển nhãn production từ version 3 về version 2 đã đăng ký trong registry, không cần rebuild hoặc redeploy code. Đây là lý do rollback bundle nhanh hơn rollback code.

## 7. Bonus

### B1 — Canary sticky

Đã cài [src/lab/canary.py](../../src/lab/canary.py) và viết 4 test riêng trong [tests/test_my_canary.py](../../tests/test_my_canary.py).

Hai test trọng tâm:

- Tăng hoặc hạ tỉ lệ canary không đổi cohort của 300 session đang mở.
- Session mới sau abort đi stable; canary session cũ được drain có kiểm soát.

Hash ổn định theo session_id chưa đủ nếu mỗi lượt lại tính quyết định dựa trên tỉ lệ canary hiện tại hoặc không lưu cohort. Sticky router phải gán và lưu cohort một lần, chỉ thay đổi cohort cho session mới; session đã mở giữ bundle cũ và session đóng mới được giải phóng.

### B2 — Drift

Đã chạy `python src/run.py drift` với log [b2-drift.txt](../../submission/evidence/b2-drift.txt).

Kết quả phân phối:

| Category | Dữ liệu thường | Mùa cao điểm |
|---|---:|---:|
| giao_tre | 25% | 57.5% |
| hang_hong | 20% | 5% |
| sai_dia_chi | 25% | 17.5% |
| hoan_tien | 25% | 10% |
| khac | 5% | 10% |

PSI = `0.6775`, mức `drift`.

Bộ peak report:

- [Eval v2 trên peak](../../submission/reports/eval-v2-peak.json)
- JSON valid đổi từ `100%` thường sang `95%` peak.
- Category accuracy đổi từ `100%` sang `85%`.
- Escalate accuracy đổi từ `90%` sang `85%`.
- Score đổi từ `96.67%` sang `88.33%`.
- p95 gần không đổi: `1159.3 ms` → `1158.3 ms`.
- Cost gần không đổi: `$0.000092/item` cả hai dataset.

Như vậy drift đầu vào làm metric production thay đổi dù bundle không đổi, vì dữ liệu đánh giá đã thay phân phối. Ngưỡng cảnh báo đề xuất: `PSI < 0.1` stable, `0.1–0.2` watch, `> 0.2` drift. Với PSI `0.6775`, nên cảnh báo và kích hoạt eval lại trên dataset peak thay vì chỉ dựa vào tỉ lệ category.

## 8. Khó khăn và cách xử lý

- **VS Code/PowerShell không tìm thấy Python qua `py -3.11`**: đã dùng executable trong `.venv\Scripts\python.exe` để chạy CLI và pytest.
- **Test ban đầu có TODO**: đã hoàn thành digest, gate và release; kết quả suite hiện tại là `24 passed`.
- **Dữ liệu Langfuse/CP1**: phần ảnh trace đã được lưu local trong `submission/evidence`; report dẫn tới ảnh và trace id trong report JSON khi đã có.
- **CP4/CP5 chưa hoàn tất**: không ghi metric giả hoặc tạo audit thủ công; tiếp tục chạy quy trình CLI và commit các file sinh ra.

## 9. Tự đánh giá

Ước tính theo rubric dựa trên phần đã hoàn thành:

| Tiêu chí | Ước tính | Ghi chú |
|---|---:|---|
| C1 — Trace ADK | 10/10 | Code TODO 2–7 và 4 ảnh trace |
| C2 — Release unit/baseline | 15/15 | Digest, registry, baseline, trace và kiểm tra bất biến |
| C3 — Eval gate | 25/25 | Gate và hai log INCONCLUSIVE/FAIL |
| C4 — Candidate/phát hành | 20/20 | v2 PASS, audit paused/promoted, PR xanh và so trace |
| C5 — Hotfix | 20/20 | V3 sinh theo MSSV, bị BLOCKED, override và rollback theo audit |
| C6 — Báo cáo/nộp bài | 10/10 theo phần repository hiện tại | Đúng MSSV/file, đủ bằng chứng, đã trạng production v2 |
| B1 — Canary | 5/5 | Sticky router, 4 test riêng |
| B2 — Drift | 5/5 | PSI, peak eval và phân tích metric |

Tổng điểm chính tự đánh giá: **100/100**. Bonus tự đánh giá: **10/10**.

Bài học quan trọng nhất: một release unit cần version, digest bất biến và bằng chứng eval; chỉ so score với một ngưỡng tuyệt đối là chưa đủ, còn phải so regression với baseline đồng thời phân biệt thiếu bằng chứng và bằng chứng cho thấy bundle hỏng.

## 10. Công cụ và tài liệu tham khảo

- [README.md](../../README.md)
- [CHECKPOINTS.md](../../CHECKPOINTS.md)
- [RUBRIC.md](../../RUBRIC.md)
- [SUBMISSION.md](../../SUBMISSION.md)
- [src/README.md](../../src/README.md)
- Công cụ AI: Claude Code được sử dụng để viết code, hướng dẫn chụp ảnh và hướng dẫn viết báo cáo.
