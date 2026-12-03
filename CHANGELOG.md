# Changelog

## [Unreleased]

### Sửa

- Maintainer dùng runbook registry tại revision đã duyệt và chạy doctor để kiểm dist/checksum của version đã served; trạng thái Index `COMPLETE` không xác nhận dist cũ còn nguyên vẹn.
- Người sửa adapter đối chiếu riêng ngân sách snapshot nguồn và validator asset trong README theo config đã pin: cùng nén 384 MiB; snapshot giải nén 256 MiB, file 32 MiB; asset giải nén 1280 MiB, file 1 GiB; mỗi tầng tối đa 20.000 member, cache snapshot tối đa 1 GiB.
- Người vận hành nhận một snapshot thống nhất: adapter tải archive bằng commit SHA và lấy name/version từ manifest trong archive, tránh asset mang version khác nội dung khi nhánh thay đổi.
- Người vận hành nhận lỗi archive/name/version/path/budget trước upload; lỗi quyền, schema và rate limit có chẩn đoán và exit thất bại.
- Người vận hành phân biệt asset hoàn chỉnh, missing và pending; producer tải lại để kiểm manifest/digest, resume asset thiếu và giữ nguyên asset đã có.
- Người vận hành nhận receipt/summary cả khi partial, gồm provenance ref/SHA/license/digest và trạng thái yêu cầu Index; workflow lưu artifact và chỉ dispatch khi có upload đã xác minh cùng secret được cấp.

### Thay đổi và nâng cấp

- Người sửa script dùng contract producer G05 revision 1 (`Package`, `Provenance`, `ReadResult`) và parser/validator UPM theo `tooling-pin.json`. Caller Python dùng các hàm `fetch`, `refs`, `repack`, `gh` cũ chuyển sang `AppsFlyer`, `GitHub`, `Http`, `Producer`; script không cung cấp shim.
- Người chạy local chuẩn bị bundle bằng `python bootstrap.py`, kiểm digest, rồi cài requirements đã pin theo README trước khi chạy mirror. CLI hỗ trợ `--doctor`, `--dry-run`, receipt/summary và `--record-index`.
- Người sửa repo chạy suite/fixture offline qua workflow Check trên Windows/Linux. Thay đổi tooling dùng revision Git; người sửa giữ nguyên version SDK vendor và asset lịch sử.
