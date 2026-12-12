# Báo cáo cá nhân · Day26 Release Gate

## 1. Thông tin

- Họ tên: Nguyễn Đình Minh
- MSSV: `2A202603898`
- Link repository: https://github.com/MinhNGD76/K5-Track2-DAY26-NguyenDinhMinh-2A202603898-LLMOps-AgentOps-Release-Observability
- Dataset: `ds-cb215bda40`
- Hệ điều hành: Windows
- Python: môi trường dự án `.venv`
- Trạng thái kiểm tra cuối:
  - `24` test công khai/pass-bổ sung đều đạt.
  - `python src/run.py status`: `production -> v1 sha256:417e8368e80dc27a`.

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

Hiện tại candidate v2 đã được tạo trong workspace nhưng chưa có report evaluation v2 hoàn chỉnh, audit `paused/promoted`, release registry version 2, PR check xanh hoặc ảnh so trace v1/v2. Vì vậy phần metric trước/sau và release promotion chưa thể ghi số liệu chắc chắn.

Các bước còn cần hoàn tất:

```powershell
python src/run.py ci --candidate release/bundles/v2.yaml
python src/run.py release --candidate release/bundles/v2.yaml --judge-timeout 0.3
python src/run.py release --candidate release/bundles/v2.yaml
```

Sau đó cần lưu report promote, merge PR có check xanh, chụp hai trace v1/v2 trên cùng một ticket và commit audit/registry.

## 6. CP5 — Báo cáo sự cố hotfix

Chưa thực hiện hoàn chỉnh CP5 trong workspace hiện tại:

- Chưa có `release/bundles/v3-hotfix.yaml`.
- Chưa có `release/audit_log.jsonl`.
- Chưa có PR check đỏ.
- Chưa có `blocked`, `override-promoted`, `rolled-back`.

Trạng thái production cuối cùng hiện vẫn là v1, chưa phải v2. Vì không có file hay dữ liệu fault sinh ra cho MSSV, báo cáo không thể ghi nhận định giả về nguyên nhân hotfix, trace hoặc giá trị gate hỏng.

Quy trình dự kiến đã được nắm rõ:

1. Chạy `python src/run.py make-fault` để sinh v3 riêng theo MSSV.
2. Mở PR và xác nhận eval-gate đỏ.
3. Chạy release candidate để nhận `BLOCKED`.
4. Dùng diff, report và ít nhất hai trace candidate để xác định trường bị đổi và biểu hiện regression.
5. Chỉ override khi có allowed override name, reason và ticket, ví dụ:

```powershell
python src/run.py release --candidate release/bundles/v3-hotfix.yaml --override emergency-promotion-v1 --reason "<ly do khan cap>" --ticket INC-<ma>
```

6. Eval production sau override để quan sát regression.
7. Rollback về đúng version v2:

```powershell
python src/run.py rollback --to-version <v2> --reason "<ly do rollback>" --ticket INC-<ma>
```

Override phải có approval rõ ràng, thời gian hiệu lực ngắn, audit reason/ticket, monitoring sau release và điều kiện rollback. Rollback bằng đổi label production nhanh hơn rollback code vì không cần build/deploy lại artifact; chỉ cần registry trỏ production về bundle v2 đã đăng ký và giữ nguyên digest.

## 7. Bonus

### B1 — Canary

Chưa làm canary. Chưa có `tests/test_my_canary.py`.

Hash sticky theo `session_id` không đủ khi assign được tính lại theo tỉ lệ canary mỗi lượt. Ở một hệ thống phải cache quyết định stable/canary theo session hoặc dùng một canary allocation state bền vững để ticket đang mở không chuyển bundle giữa chừng.

### B2 — Drift

Chưa chạy drift. Chưa có log `drift` hoặc report peak.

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
| C4 — Candidate/phát hành | chưa đạt đầy đủ | v2 đã tạo, chưa có v2 eval/CI/audit |
| C5 — Hotfix | chưa đạt | Chưa sinh v3, audit và rollback |
| C6 — Báo cáo/nộp bài | chưa đạt đầy đủ | Báo cáo đã hoàn chỉnh theo trạng thái thực tế, còn thiếu phần nộp cuối |

Tổng điểm chính ước tính phần hiện tại: **50/100** nếu tính C1+C2+C3 đầy đủ. C4/C5/C6 có thể bổ sung khi hoàn thành artifact bắt buộc.

Bài học quan trọng nhất: một release unit cần version, digest bất biến và bằng chứng eval; chỉ so score với một ngưỡng tuyệt đối là chưa đủ, còn phải so regression với baseline đồng thời phân biệt thiếu bằng chứng và bằng chứng cho thấy bundle hỏng.

## 10. Công cụ và tài liệu tham khảo

- [README.md](../../README.md)
- [CHECKPOINTS.md](../../CHECKPOINTS.md)
- [RUBRIC.md](../../RUBRIC.md)
- [SUBMISSION.md](../../SUBMISSION.md)
- [src/README.md](../../src/README.md)
- Công cụ AI: Claude Code được sử dụng để viết code, hướng dẫn chụp ảnh và hướng dẫn viết báo cáo.
