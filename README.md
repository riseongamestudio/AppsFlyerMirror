# AppsFlyer Mirror

Bản mirror gói `appsflyer-unity-plugin` của AppsFlyer, để registry [RiseOn UPM](https://github.com/riseongamestudio/upm) phục vụ.

- Gói UPM của AppsFlyer là đầu nhánh `upm` của repo [appsflyer-unity-plugin](https://github.com/AppsFlyerSDK/appsflyer-unity-plugin), bị ghi đè mỗi lần ra bản mới, và cây của mỗi tag phát hành `v<version>` (bỏ bản release candidate và bản Strict).
- Workflow `Mirror` chạy mỗi ngày và chép mọi version tìm thấy ở đó mà chưa có ở đây. Version lấy theo `package.json` của chính AppsFlyer. Muốn có ngay thì chạy tay bằng Actions > Mirror > Run workflow.
- Mỗi version là một Release mang tên version đó, ví dụ `7.0.42`, chứa file `appsflyer-unity-plugin-<version>.tgz`. File đã lên Release thì không bao giờ bị tải lên lại.

## Dùng trong project

Thêm registry RiseOn vào `Packages/manifest.json`, rồi khai gói theo version như gói Unity thường:

```json
"scopedRegistries": [
  {
    "name": "RiseOn",
    "url": "https://upm.riseongamestudio.com",
    "scopes": [ "com.riseon", "com.google.firebase", "appsflyer-unity-plugin" ]
  }
]
```

```json
"appsflyer-unity-plugin": "7.0.42"
```

Version 7.x cần Unity 2023.1 trở lên (trường `unity` trong `package.json` của AppsFlyer); project Unity 2022 dùng version 6.x. Project đã có registry RiseOn thì chỉ cần khai gói.
