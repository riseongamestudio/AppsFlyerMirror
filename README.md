# AppsFlyer Mirror

Người dùng Unity lấy gói `appsflyer-unity-plugin` của AppsFlyer qua registry [RiseOn UPM](https://github.com/riseongamestudio/upm). Repo này lưu tarball trong GitHub Release; registry giữ metadata và URL tải.

## Dùng trong project Unity

Người cài thêm registry vào `Packages/manifest.json`, rồi khai version cần dùng:

```json
"scopedRegistries": [
  {
    "name": "RiseOn",
    "url": "https://upm.riseongamestudio.com",
    "scopes": [ "com.riseon", "com.google.firebase", "appsflyer-unity-plugin" ]
  },
  {
    "name": "OpenUPM",
    "url": "https://package.openupm.com",
    "scopes": [ "com.google", "com.cysharp", "com.annulusgames" ]
  }
],
"dependencies": {
  "appsflyer-unity-plugin": "7.0.42"
}
```

Người cài đối chiếu trường `unity` và dependencies trong manifest của version đã chọn. Version `7.0.42` khai Unity `2023.1`; người dùng Unity 2022 chọn version có yêu cầu Unity phù hợp. Project đã có hai registry trên chỉ cần khai dependency.

## Người vận hành mirror

Maintainer chạy workflow **Mirror** bằng Actions > Mirror > Run workflow hoặc dùng lịch hằng ngày. Mỗi version có Release mang tên version và asset `appsflyer-unity-plugin-<version>.tgz`.

Maintainer đọc artifact `mirror-receipt` và bảng summary để biết các trạng thái `discovered`, `existing`, `mirrored`, `404`, `rejected`, `failed`. Producer trả exit 1 khi có lỗi; upload tốt trong lượt partial vẫn được ghi nhận. Receipt giữ từng ref/SHA, URL nguồn, SHA-256 archive nguồn, digest asset tải lại, license/notice và chẩn đoán HTTP/stderr.

Người đối chiếu nguồn xem `sourceRefs` và `sourceSummary`: adapter resolve đầu nhánh `upm` một lần, lấy SHA commit của mọi tag `vX.Y.Z` từ API, rồi tải archive bằng SHA đó. Adapter đọc name/version từ chính archive và chỉ đổi root thành `package/`; bytes file vendor và license giữ nguyên. Tag release candidate/Strict được loại khỏi inventory. Tag thiếu manifest có trạng thái `not-upm`; tag khai tên gói khác có trạng thái `other-package`. Archive tag trả HTTP 404 được ghi riêng. Lỗi schema/quyền/rate limit hoặc archive hỏng làm discovery dừng trước mọi upload.

Người kiểm trùng version xem `duplicate-version` và SHA của từng ref. Adapter ưu tiên nhánh `upm`, rồi thứ tự tag của GitHub; một SHA chỉ tải một lần khi có archive. Version dùng để phát hành luôn lấy từ manifest; tên tag chỉ nhận diện version unavailable khi archive trả 404. Producer giữ asset hoàn chỉnh đã có, kiểm manifest/digest của chính asset ấy và không thay bytes vì snapshot upstream cùng version đã đổi.

Maintainer xử lý `ASSET_PENDING`, asset hỏng hoặc digest sai theo đúng ID trong receipt. Producer chỉ upload asset còn thiếu; producer không xóa hay clobber asset có sẵn. Maintainer dùng [runbook registry](https://github.com/riseongamestudio/upm/blob/e5542e61a264342e4cca91761aa0f976b6de8728/docs/troubleshooting.md) để quyết định phục hồi; asset đã phục vụ phải giữ nguyên URL/bytes. Maintainer chạy doctor theo runbook để tải dist và đối chiếu checksum đã phục vụ; Index bỏ qua version đã served nên trạng thái `COMPLETE` không xác nhận dist cũ còn nguyên vẹn.

Registry maintainer đọc `indexRequest`: Mirror chỉ yêu cầu Index sau upload đã xác minh và khi repo được cấp `UPM_INDEX_TOKEN`. `INDEX_REQUESTED` xác nhận dispatch được chấp nhận; registry maintainer kiểm Index/Pages để xác nhận phục vụ. Khi thiếu secret hoặc dispatch lỗi, maintainer chạy Index tay hoặc chờ lịch Index. Release được tạo ngoài workflow cần cùng bước Index đó. Org admin quản secret dispatch; quyền ghi Release của workflow thuộc token repo.

Repo maintainer bật lại lịch đã bị GitHub tắt trong trang Actions hoặc bằng lệnh quản trị workflow. Lịch đã tắt cần một tác nhân ngoài lượt cron để bật lại.

## Kiểm local và nâng cấp tooling

Người sửa dùng Python 3.11+, GitHub CLI và [CONTRIBUTING](CONTRIBUTING.md). Bootstrap, producer và hai workflow đọc cùng SHA/digest trong `tooling-pin.json`; người kiểm chạy từ bản chép repo thử:

```powershell
python bootstrap.py
python mirror.py --verify-tooling
python -m pip install -r .riseon-tooling/tools/riseon/requirements.txt
python -B -m unittest discover -s tests -v
python -B examples/fixture_adapter.py
```

Người kiểm có bundle hoặc clone UPM đúng bytes đã pin dùng `python bootstrap.py --source <thu-muc-UPM>` để chuẩn bị offline. Bootstrap xác minh digest trước khi import hoặc cài dependency; bundle đã tồn tại phải khớp pin.

Người vận hành đặt `GITHUB_REPOSITORY=riseongamestudio/AppsFlyerMirror` và cấp xác thực GitHub cho CLI khi chạy local. Người kiểm dùng `python mirror.py --dry-run` để kiểm archive nguồn và asset hiện hữu, hoặc `python mirror.py --doctor` để phân loại asset hiện hữu; cả hai chế độ chỉ đọc dịch vụ. Chỉ `python mirror.py` thực hiện create/upload. Người kiểm đổi nơi ghi bằng `--receipt <path>` và `--summary <path>`.

Người sửa adapter giữ contract G05 `Package` / `Provenance` / `ReadResult`, parser SemVer và validator chung đã pin để kiểm path/root/type/manifest/dependencies. Người kiểm đối chiếu ngân sách của từng tầng với `tools/riseon/config.py` tại SHA `c5006c5395a7ef9806dcedc9b7e26dd42c3be0f2` trong `tooling-pin.json` và `mirror.py`:

| Tầng kiểm tra | Archive nén tối đa | Tar giải nén tối đa | Mỗi file tối đa | Member tối đa |
|---|---|---|---|---|
| Snapshot nguồn (`AppsFlyer.snapshot`) | 384 MiB | 256 MiB | 32 MiB | 20.000 |
| Asset qua validator chung (`read_archive`) | 384 MiB | 1280 MiB | 1 GiB | 20.000 |

Người sửa adapter giữ cache snapshot tối đa 1 GiB (`MAX_CACHE_BYTES` trong `mirror.py`); snapshot nguồn phải qua giới hạn riêng trước khi repack và kiểm bằng validator asset. Người sửa giữ bytes C# hãng, không áp định dạng hoặc gate Odin của RiseOn lên SDK.

Người sửa tooling đọc [CHANGELOG](CHANGELOG.md), cập nhật pin sau khi duyệt bundle, rồi chạy suite và fixture trên Windows/Linux. Repo không có package UPM của RiseOn để tăng version; thay đổi script/workflow được định danh bằng commit. Người sửa không đổi version SDK vendor để phát hành tooling.
