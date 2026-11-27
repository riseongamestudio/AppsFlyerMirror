# AppsFlyer Mirror

Bản mirror gói `appsflyer-unity-plugin` của AppsFlyer, để registry [RiseOn UPM](https://github.com/riseongamestudio/upm) phục vụ.

- AppsFlyer chỉ phát hành gói UPM dưới dạng đầu nhánh `upm` của repo [appsflyer-unity-plugin](https://github.com/AppsFlyerSDK/appsflyer-unity-plugin), và ghi đè nhánh đó mỗi lần ra bản mới.
- Workflow `Mirror` chạy mỗi ngày và chép version đang ở đầu nhánh, nếu version đó chưa có ở đây. Version lấy theo `package.json` của chính AppsFlyer. Muốn có ngay thì chạy tay bằng Actions > Mirror > Run workflow.
- Mỗi version là một Release mang tên version đó, ví dụ `7.0.42`, chứa file `appsflyer-unity-plugin-<version>.tgz`. File đã lên Release thì không bao giờ bị tải lên lại.

Dùng gói này qua registry; cách khai trong project xem README của repo `upm`.