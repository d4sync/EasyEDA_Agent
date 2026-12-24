# EasyEDA_Agent

*[English](README.en.md)*

Bộ kỹ năng và công cụ để AI agent (Claude Code và các agent tương tự) **tự thiết kế và soát lỗi mạch in trong EasyEDA Pro**: từ ý tưởng, sơ đồ, đặt linh kiện, đi dây thủ công, mô phỏng, tới file Gerber.

Agent làm việc như một kĩ sư layout: tự quyết định từng đường dây, chụp ảnh board để tự nhìn và tự sửa, rồi chứng minh bằng các phép kiểm tra độc lập. Không dùng autoroute.

<p align="center">
  <img src="docs/images/board_3d.png" alt="Board 4 lớp do agent đi dây" height="440" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/images/board_thuc_te.png" alt="Board HAT gắn với Raspberry Pi 5 trong khung 3D" height="440" />
</p>

<p align="center"><em>Board thật đã làm bằng quy trình này: HAT cho Raspberry Pi 5, 86 × 137 mm, 4 lớp, 328 linh kiện, có sạc 2 pin, USB hub, màn hình, bàn phím, âm thanh. Ảnh chụp từ khung 3D của EasyEDA Pro. Board này chưa được sản xuất.</em></p>

## Làm được gì

| | |
|---|---|
| ![Nhiệt](docs/images/heat.jpg) | ![Dòng](docs/images/current.jpg) |
| **Nhiệt độ** từng linh kiện, tính trên đồng thật của board | **Dòng điện**, sụt áp, via nào quá tải |
| ![Cắt lớp](docs/images/section.jpg) | ![Đi dây](docs/images/routing.jpg) |
| **Kiểm tra va chạm 3D** với Pi 5, vỏ máy, tản nhiệt qua file STEP | **Đi dây 45° thủ công**, vùng đồng công suất, via tản nhiệt |

- Vẽ sơ đồ bằng code, chọn linh kiện LCSC còn nhiều hàng, tải và đọc datasheet.
- Kiểm tra: DRC, ngắn mạch và hở mạch ngay trên Gerber, đường hồi tiếp, cặp vi sai, trở kháng, ESD, khả năng sản xuất, tồn kho.
- Soát một board **có sẵn** bằng một lệnh, kể cả board không làm bằng bộ này.
- Lập đội agent đóng vai kĩ sư khó tính, soát độc lập rồi phản biện nhau.
- Giữ đúng quy cách JLCPCB không phát sinh phụ phí.

## Cài đặt

Cần có [EasyEDA Pro](https://easyeda.com/page/download) (bản 4.1 trở lên), [Python](https://www.python.org/downloads/) 3.10 trở lên và [Claude Code](https://claude.com/claude-code).

Tải repo này về, mở terminal trong thư mục và chạy:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

macOS và Linux: `sh install.sh` (chưa thử trên hai hệ này).

## Dùng

1. Mở EasyEDA Pro.
2. Tạo một thư mục trống cho board, mở Claude Code trong đó.
3. Nói điều bạn muốn. Ví dụ:

> Làm cho mình một board đồng hồ thông minh dùng ESP32, sạc USB-C, tự quyết hết và báo mình khi xong.

> Soát giúp mình board đang mở trong EasyEDA, đừng sửa gì, chỉ báo lỗi.

> Cho một đội agent chuyên gia PCB phản biện nhau về layout này.

Dùng agent khác: bảo nó đọc file `AGENTS.md`.

## Cần biết

- Kết quả mô phỏng là **tính toán, không phải đo**. Board có đạt EMC hay không chỉ phòng thí nghiệm mới xác nhận được.
- Hãy tự xem lại trước khi đặt hàng. Agent không tự đặt hàng hay thanh toán.
- EasyEDA cập nhật thường xuyên. Agent có lệnh tự kiểm tra tương thích và hướng dẫn cách thích ứng.
- Repo này không phải sản phẩm của EasyEDA, JLCPCB hay LCSC.
