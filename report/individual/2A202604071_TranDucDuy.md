# Báo cáo cá nhân · Day26 Release gate — TranDucDuy-2A202604071

## 1. Thông tin

- Họ tên: Trần Đức Duy
- MSSV (trùng `student.yaml`): `2A202604071`
- Email: `tran85122@gmail.com`
- Link repository: `https://github.com/tran85122-afk/K5-Track2-DAY26-TranDucDuy-2A202604071-LLMOps-AgentOps-Release-Observability`
- Dataset version (in ra khi chạy `eval`): `ds-6a69216b64` (dữ liệu thường), `ds-632354658a` (dữ liệu `peak`)
- Hệ điều hành / Python: Windows / Python 3.12.10

## 2. CP1 — Trace agent ADK

- Trace Example 1 (span tool), Example 2 (tên/tag/metadata), Example 3 (span từng agent), Example 4 (score):
  - Example 1 (`hello_agent` + tool `say_hello`): `trace_id = 92cfc141426b4dac63638f17eecff5f5` — `submission/evidence/cp1_ex1_hello_agent.png`
  - Example 2 (`hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example=named-trace`): `trace_id = a07805c87e09602193b7bc5be7c4f577` — `submission/evidence/cp1_ex2_named_trace.png`
  - Example 3 (`research-pipeline`, span `researcher` -> `writer`): `trace_id = 47cd42c53b86749e52b67210c69d228d` — `submission/evidence/cp1_ex3_research_pipeline.png`
  - Example 4 (`adk-request`, score `user-feedback = 1` NUMERIC): `trace_id = 67f91a74f11d03bc958987f177c43a9a` — `submission/evidence/cp1_ex4_scored_trace.png`
- Vì sao Example 2 phải dùng `run_async()`:
  - `propagate_attributes(...)` không gắn attribute vào một span cụ thể mà đặt `trace_name`, `tags`, `metadata` vào OpenTelemetry context (lưu bằng `contextvars`). Chỉ những span được tạo **trong khi context đó còn active** mới nhận các attribute này.
  - `runner.run()` là wrapper sync: nó tạo một **thread mới**, trong thread đó gọi `asyncio.run(...)` với event loop mới rồi mới chạy `run_async()`. Thread mới mặc định có `contextvars` rỗng, nên nếu wrapper không tự copy context thì span `invocation`/`agent_run`/`call_llm` sinh ra trong thread đó không thấy context của `with propagate_attributes(...)` → trace mất tên, tag, metadata và có thể bị tách thành trace rời.
  - Khi kiểm tra `google-adk 2.16.1` trong `.venv` của mình (`google/adk/runners.py`, hàm `run`), bản này đã thêm `contextvars.copy_context().run` khi tạo thread để vá đúng lỗi trên. Tuy vậy, đây là chi tiết cài đặt của một phiên bản, không phải điều được đảm bảo; ngoài ra `run()` còn chặn event loop của hàm `async` đang gọi nó. `run_async()` chạy ngay trong coroutine hiện tại, cùng event loop và cùng context, nên attribute chắc chắn đi vào mọi span con.
  - Bằng chứng từ trace của mình: trace Example 2 `a07805c87e09602193b7bc5be7c4f577` (`submission/evidence/cp1_ex2_named_trace.png`) có tag `google-adk`, `cookbook` và metadata `example = named-trace`, đồng thời toàn bộ cây span `invocation [hello_app]` → `agent_run [hello_agent]` → `call_llm`, `say_hello`, `call_llm` nằm trong **cùng một trace**. Ngược lại, trace Example 1 `92cfc141426b4dac63638f17eecff5f5` chạy bằng `runner.run()` ngoài `propagate_attributes` nên không có tag/metadata nào; cây span của nó vẫn liền một trace, khớp với việc bản 2.16.1 đã copy context sang thread.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a`
- Trường nào nằm trong digest, trường nào không, vì sao:
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools` — đây là các trường quyết định trực tiếp hành vi, chất lượng, độ trễ và chi phí của trợ lý.
  - **Không nằm trong digest:** `name`, `description`, `commit_message`, v.v. — đây là metadata mô tả cho con người đọc, thay đổi chúng không làm đổi hành vi runtime của model.
- Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`):
  - `n = 20`, `scored = 20` (`judge_coverage = 100.0%`)
  - `score = 76.7%` (`category = 95.0%`, `priority = 50.0%`, `escalate = 85.0%`)
  - `json_valid_rate = 100.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1073.5 ms`, `cost_per_item_usd = $0.000064`
- Field yếu nhất và 2 trace minh họa:
  - Field yếu nhất: **`priority`** (`50.0%`, sai 10/20 ticket).
  - Trace 1: `T002` — `trace_id = 754bbbb43e5e96986f6ceb39fdb923d6` (trong `submission/reports/rel-34d16ec09e-baseline.json`, ảnh `submission/evidence/cp4_v1_t002_trace.png`). Ticket: "Đơn LX887507 ghi sai số nhà nên shipper không tìm được, đang bị giữ ở bưu cục Vinh." Gold `priority = P2`, v1 trả `P3` (category `sai_dia_chi` và escalate `false` vẫn đúng) → đánh giá thấp mức khẩn cấp của đơn đang bị giữ. (Lưu ý: ảnh `submission/evidence/cp2_v1_t002_trace.png` là trace `c2d38a58b74f7714d151b293e5b74696` của lần chạy `eval` v1 đầu tiên; vì mock LLM deterministic trên cùng version `v1-417e8368` nên output giống hệt.)
  - Trace 2: `T005` — `trace_id = 3e5227362872f3198628a4e99224957d` (trong `submission/reports/eval-v1-417e8368.json`). Ticket: đơn LX776116 quá hạn 5 ngày, vẫn "đang vận chuyển" ở kho Cần Thơ. Gold `priority = P2`, v1 trả `P3` (category `giao_tre` đúng).
  - Trong 10 ticket sai priority của v1, 7 ticket bị hạ mức (T002, T005, T016, T048: P2→P3; T021, T033: P1→P3; T007: P1→P2) và 3 ticket bị nâng mức (T022, T050: P3→P2; T051: P3→P1). Prompt v1 chỉ ghi "priority là P1, P2 hoặc P3" mà không có tiêu chí phân mức → v2 thêm quy tắc P1/P2/P3 vào prompt.
  - Ảnh lọc Langfuse theo version `v1-417e8368`: `submission/evidence/cp2_v1_filtered_list.png`, ảnh trace `T002`: `submission/evidence/cp4_v1_t002_trace.png` (và ảnh lần chạy đầu `submission/evidence/cp2_v1_t002_trace.png`).
- Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:
  - Khi sửa `v1.yaml` sau khi đã `init`, digest tính lại từ file sẽ khác với digest lưu trong `release/registry.json`, nên `run_release` / `eval --label production` từ chối chạy và báo lỗi version trong registry là bất biến. Điều này đúng vì nếu sửa trực tiếp file của version cũ, nhãn `production` không còn đảm bảo tái lập đúng cấu hình đã được gate/đo đạc; mọi thay đổi hành vi phải tạo bundle/version mới.

## 4. CP3 — Eval gate

- Lần INCONCLUSIVE:
  - Lệnh: `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10` rồi `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/evidence/eval-v1-limit10.json`
  - Kết quả: `GATE (gate-v1): INCONCLUSIVE` (exit code `2`), log lưu tại `submission/evidence/cp3_gate_inconclusive.txt`
  - Lý do: `candidate: n=10 < min_samples=15`
- Lần thử với bundle `scratch/` (`scratch/v1-temp.yaml`, đổi `temperature: 0.2 -> 0.9`):
  - Lệnh: `python src/run.py eval --bundle scratch/v1-temp.yaml` rồi `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json`
  - Kết quả: `GATE (gate-v1): FAIL` (exit code `1`), log lưu tại `submission/evidence/cp3_gate_temp.txt`
  - Check đạt/hỏng: `json_valid_rate` (`1.0 >= 0.95`), `tool_error_rate` (`0.0 <= 0.05`), `p95_latency_ratio` (`1.0 <= 1.3`), `cost_ratio` (`1.0 <= 2.0`) đều đạt; **hỏng `score_drop`** (`0.0333 > 0.02`, do score tụt từ `76.7%` xuống `73.3%`).
- INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:
  - `FAIL` nghĩa là **đã đủ bằng chứng** (`n >= 15`, `judge_coverage >= 0.9`) và chất lượng/hiệu năng **không đạt policy**. `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng** để kết luận (ví dụ mẫu quá ít hoặc judge chưa chấm đủ). Nếu coi `INCONCLUSIVE` là `PASS`, hệ thống sẽ để lọt bản lỗi khi hạ tầng chấm điểm hoặc tập eval bị thiếu.
- Vì sao `score_drop` so với baseline:
  - So với baseline giúp phát hiện trường hợp chất lượng **tụt vài điểm nhưng vẫn qua mọi ngưỡng tuyệt đối**. Chính lần thử `scratch/v1-temp.yaml` của mình là ví dụ: `json_valid_rate = 100%` (≥ 95%) và `tool_error_rate = 0%` (≤ 5%) đều đạt, nhưng `score` tụt từ `76.7%` xuống `73.3%` (`category` 95% → 90%, `escalate` 85% → 80%). Chỉ check `score_drop = 0.0333 > 0.02` mới bắt được regression này.
  - Ngoài ra mức "tốt" của `score` phụ thuộc bộ ticket: cùng bundle v2 đạt `90.0%` trên `ds-6a69216b64` nhưng chỉ `78.3%` trên `ds-632354658a` (peak). Một ngưỡng tuyệt đối cố định vì vậy sẽ hoặc quá lỏng hoặc quá chặt; so với baseline chạy trên **cùng** bộ ticket mới công bằng.

## 5. CP4 — Candidate và phát hành

- Bạn sửa gì trong `v2.yaml`, nhắm vào điểm yếu nào ở CP2:
  - Trong `release/bundles/v2.yaml` (`sha256:5a27393439096ea9`, vẫn giữ `model: logix-mini`), hạ `temperature` từ `0.2` xuống `0.1` và bổ sung quy tắc phân loại `P1 / P2 / P3` rõ ràng trong `prompt` để khắc phục điểm yếu `priority` (`50.0%`) ở CP2.
- Metric v1 → v2:

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:5a27393439096ea9`) |
|---|---|---|
| score | 76.7% | 90.0% |
| category / priority / escalate | 95.0% / 50.0% / 85.0% | 95.0% / 90.0% / 85.0% |
| p95 latency | 1074 ms (1073.5 ms) | 1109 ms |
| cost / item | $0.000064 | $0.000077 |

- Đánh đổi cost/latency so với giới hạn trong policy:
  - `p95_latency_ratio = 1.0332 <= 1.3` (tăng ~3.3%, rất an toàn so với trần +30%).
  - `cost_ratio = 1.2031 <= 2.0` (tăng ~20.3% do prompt dài hơn, vẫn dưới trần 2.0x).
  - Đổi lại `priority_acc` tăng từ `50.0%` lên `90.0%` (+40 điểm %) và `score` chung tăng +13.3 điểm %.
- Release `paused` (judge-timeout) và `promoted`:
  - `paused`: `release_id = rel-4614ca2531`, `judge_coverage = 0.750 < 0.9` → `INCONCLUSIVE` → `PAUSED`, evidence: `submission/reports/rel-4614ca2531-{baseline,candidate,gate}.json`.
  - `promoted`: `release_id = rel-34d16ec09e`, `PASS` → `PROMOTED` (`production -> v2`), evidence: `submission/reports/rel-34d16ec09e-{baseline,candidate,gate}.json`.
- Link PR có check `eval-gate` xanh: https://github.com/tran85122-afk/K5-Track2-DAY26-TranDucDuy-2A202604071-LLMOps-AgentOps-Release-Observability/pull/1 (ảnh: `submission/evidence/cp4_pr1_eval_gate_green.png`, đã merge `87038fe`)
- So sánh trace v1 và v2 trên cùng một ticket (`T002`):
  - `v1`: `trace_id = 754bbbb43e5e96986f6ceb39fdb923d6` (`priority: False`, `latency = 1007.6 ms`, `cost = $0.0000645`) — `submission/evidence/cp4_v1_t002_trace.png`
  - `v2`: `trace_id = 07e1f55c83cc8ecc8f6a212d974af30c` (`priority: True`, `latency = 1043.6 ms`, `cost = $0.0000780`) — `submission/evidence/cp4_v2_t002_trace.png`

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC theo `release/audit_log.jsonl`):
  - `2026-12-12T08:20:57+00:00` | `rel-ce07c51b3d` | Hotfix `v3-hotfix.yaml` (`sha256:8efcf6e4b1ac0700`) chạy gate `FAIL` → **`blocked`** (production giữ `v2`).
  - `2026-12-12T08:21:33+00:00` | `rel-aad70264e2` | Sales ép phát hành bằng `--override emergency-promotion-v1 --ticket INC-2601` → **`override-promoted`** (production sang `v3`).
  - `2026-12-12T08:21:38+00:00` | `eval --label production` (`submission/reports/eval-v3-hotfix-8efcf6e4.json`) | Phát hiện regression trên production: `p95 = 1952 ms`, `cost/item = $0.001282`.
  - `2026-12-12T08:21:41+00:00` | `rel-3422f4ba6d` | Chạy `rollback --to-version 2 --ticket INC-2601` → **`rolled-back`** (production quay lại `v2`).
- **Thay đổi trong hotfix** (`diff` với v2):
  - Trường pinned duy nhất thay đổi: `model`: `"logix-mini"` → `"logix-pro"`.
- **Nguyên nhân gốc** và chuỗi bằng chứng:
  - Đồng nghiệp đổi `model` từ `logix-mini` sang `logix-pro` với commit message *"Nâng model để tăng chất lượng phân loại"*.
  - Biểu hiện trên trace của `v3-hotfix` (`rel-ce07c51b3d-candidate.json`):
    - `T002` (`trace_id = ae6fe3cb75200e5665039157b1eee083`): `latency = 1886.2 ms`, `cost = $0.001300` (so với v2: `1043.6 ms`, `$0.000078`) — `submission/evidence/cp5_v3_hotfix_preview.png`, `submission/evidence/cp5_v3_hotfix_metadata.png`.
    - `T005` (`trace_id = 08192760ea65ab461917e10be930c094`): `latency = 1961.9 ms`, `cost = $0.001295`.
  - Check gate hỏng:
    - `p95_latency_ratio = 1.7595` (không đạt `<= 1.3`, p95 tăng từ `1109 ms` lên `1952 ms`).
    - `cost_ratio = 16.6494` (không đạt `<= 2.0`, chi phí tăng từ `$0.000077` lên `$0.001282`/item — gấp 16.65 lần).
- **Nếu policy chỉ có ngưỡng tuyệt đối**, lỗi này có bị bắt không?
  - **Không.** Trên `v3-hotfix`, `json_valid_rate = 100.0%` (`>= 0.95`), `tool_error_rate = 0.0%` (`<= 0.05`), và `score = 90.0%` (bằng đúng `v2`, `score_drop = 0.0`). Chỉ các check tương đối so với baseline (`p95_latency_ratio` và `cost_ratio`) mới chặn được lỗi phình chi phí và độ trễ này.
- **Override:**
  - `reason`: `"Sales yeu cau hotfix gap trong toi nay"`, `ticket`: `INC-2601`.
  - Kiểm soát override: chỉ cho phép các tên trong `allowed_overrides`, bắt buộc kèm `reason` + `ticket` sự cố có thật, yêu cầu 2 người phê duyệt (tech lead + on-call), tự động đặt thời hạn hết hiệu lực / cảnh báo bắt buộc review lại sau sự cố.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2601`
  - Thời gian thực hiện: dưới 1 giây (chỉ cập nhật con trỏ nhãn `production` trong `registry.json` và ghi 1 dòng vào `audit_log.jsonl`).
  - Nhanh hơn rollback code vì không phải rebuild image, không chạy lại CI/deploy pipeline; mọi bundle/digest cũ đều bất biến và sẵn sàng trỏ lại.
- **Phòng ngừa:**
  - Giữ chặt các ngưỡng tương đối (`cost_ratio_max`, `p95_latency_ratio_max`) trong `policy.yaml`, thêm rule CI cảnh báo/chặn đổi `model` sang tier đắt hơn nếu không có approval riêng, và bật budget alert theo `version_label` trên Langfuse.
- Link PR có check `eval-gate` đỏ: https://github.com/tran85122-afk/K5-Track2-DAY26-TranDucDuy-2A202604071-LLMOps-AgentOps-Release-Observability/pull/2 (ảnh: `submission/evidence/cp5_pr2_eval_gate_red.png`, để mở và không merge)

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py`, `tests/test_my_canary.py`):**
  - 2 test tự viết kiểm tra: (1) `test_sticky_assignment_when_percent_increases`: session đã gán `"stable"` ở mức 5% vẫn giữ nguyên `"stable"` khi tăng `canary_percent` lên 60%, trong khi session mới được áp dụng tỉ lệ mới; (2) `test_abort_drains_existing_canary_and_routes_new_to_stable`: `abort()` đưa `canary_percent = 0`, route session mới về `"stable"`, trả về danh sách session `"canary"` đang mở (sắp xếp tăng dần) để drain có kiểm soát mà không cắt ngang session đang chạy.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: hash chỉ cố định giá trị `bucket(session_id)` trong `0..99`. Nếu mỗi lượt lại so `bucket(session_id) < canary_percent` hiện tại mà không lưu `assignments[session_id]`, thì khi tăng tỉ lệ canary (5% → 25% → 50%), các session đang mở có `bucket` nằm trong `[5, 25)` sẽ bị đổi cohort giữa chừng từ `stable` sang `canary`.
- **B2 — Drift (`src/lab/drift.py`):**
  - Chạy `python src/run.py drift` (log lưu tại `submission/evidence/b2_drift.txt`): `PSI = 0.4270 -> drift` (`> 0.2`), chủ yếu do tỷ lệ `giao_tre` tăng mạnh từ `35.0%` lên `57.5%` trong mùa cao điểm (`ds-632354658a`).
  - Chạy `python src/run.py eval --label production --dataset peak` (`submission/reports/eval-v2-5a273934.json`): dù bundle `v2` không đổi, `score` tụt từ `90.0%` xuống `78.3%` (`category` 95.0% → 75.0%, `escalate` 85.0% → 70.0%, `json_valid` 100.0% → 90.0%).
  - Đề xuất ngưỡng cảnh báo để tránh báo động giả: dùng cửa sổ trượt đủ lớn (ví dụ theo ngày/giờ với `n >= 100` ticket), kết hợp ngưỡng PSI (`0.1–0.2` mức `watch`, `> 0.2` mức `drift`) với điều kiện kéo dài qua 2–3 cửa sổ liên tiếp hoặc đi kèm sụt giảm `json_valid_rate` / `score`.

## 8. Khó khăn và cách xử lý

- Khi chạy `src/part1_adk_tracing.py` (CP1) với model mặc định `gemini-3.5-flash` trên free tier, gặp lỗi `429 RESOURCE_EXHAUSTED` (giới hạn 5 RPM). Xử lý bằng cách chạy với `GEMINI_MODEL=gemini-3.5-flash-lite` theo gợi ý trong `.env.example`, toàn bộ 4 example chạy thành công và gửi đủ trace lên Langfuse.
- Khi thử `eval --limit 10` trên `v1.yaml` ở CP3, CLI ghi đè file `submission/reports/eval-v1-417e8368.json`, nên đã sao chép bản `limit=10` sang `submission/evidence/eval-v1-limit10.json` rồi chạy lại `eval --label production` để giữ đúng baseline `n=20`. Hệ quả: trace id T002/T005 chụp ban đầu (`c2d38a58…` trong `cp2_v1_t002_trace.png`) thuộc lần chạy cũ đã bị ghi đè, không còn trong `eval-v1-417e8368.json`. Vì mock LLM deterministic nên output giống hệt, và để coach đối chiếu đúng ảnh với report JSON, mục CP2 dẫn trace T002 `754bbbb4…` (có trong `rel-34d16ec09e-baseline.json`, kèm ảnh `cp4_v1_t002_trace.png`) và trace T005 `3e522736…` (có trong `eval-v1-417e8368.json`).

## 9. Tự đánh giá

- Điểm tự chấm dự kiến theo `RUBRIC.md`:
  - C1: 9/10 — đủ 4 trace; ảnh Example 2 thấy tag + metadata nhưng không chụp được dòng tên trace `hello-agent-request` trong danh sách trace.
  - C2: 14/15 — test digest pass, report v1 chạy lại khớp, có ảnh lọc theo version; tự trừ 1 điểm vì ảnh `cp2_v1_t002_trace.png` thuộc lần chạy trước khi report v1 bị ghi đè nên phải đối chiếu bằng ảnh `cp4_v1_t002_trace.png` (xem mục 8).
  - C3: 25/25 — test gate pass; có lần INCONCLUSIVE (`n=10 < 15`) và FAIL (`score_drop = 0.0333`) với log khớp report.
  - C4: 20/20 — v2 PASS (priority 50% → 90%), có `paused` + `promoted`, PR check xanh.
  - C5: 20/20 — v3 BLOCKED do `cost_ratio = 16.65`, `p95_latency_ratio = 1.76`; override có reason + ticket; rollback về v2; PR check đỏ.
  - C6: 9/10 — đủ file theo SUBMISSION; phần tự đánh giá còn ngắn.
  - Bonus B1 + B2: 10/10.
- Điểm mình còn yếu: lúc đầu chưa để ý `eval` ghi đè report cùng tên file, dẫn đến mất report gốc và phải dò lại trace id; lần sau sẽ dùng `--out` cho mọi lần chạy thử.
- Điều học được nhiều nhất: hiểu rõ sự khác biệt giữa version bất biến (định danh bằng content digest) với nhãn di động (`production`), cách eval gate bảo vệ cả `INCONCLUSIVE` lẫn các chỉ số tương đối (`score_drop`, `cost_ratio`, `p95_latency_ratio`), và quy trình rollback tức thì bằng dời nhãn.

## 10. Tài liệu tham khảo

- Tài liệu lab: `README.md`, `CHECKPOINTS.md`, `RULES.md`, `RUBRIC.md`, `SUBMISSION.md`.
- Công cụ AI đã sử dụng: Antigravity (hỗ trợ cài đặt môi trường, viết code TODO cho CP1–CP4 và Bonus B1–B2, kiểm tra CLI và tổng hợp số liệu/trace_id vào báo cáo).
