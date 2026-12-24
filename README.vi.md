<div align="center">

# EasyEDA_Agent

**Để AI agent tự thiết kế và soát lỗi mạch in trong EasyEDA Pro — không dùng autoroute.**

<p>
  <img src="https://img.shields.io/badge/EasyEDA%20Pro-4.1%2B-2f6feb?style=flat-square" alt="EasyEDA Pro 4.1+" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Agent-Claude%20Code-d97757?style=flat-square" alt="Claude Code" />
  <img src="https://img.shields.io/badge/Routing-Th%E1%BB%A7%20c%C3%B4ng%2045%C2%B0-1f883d?style=flat-square" alt="Đi dây thủ công 45°" />
</p>

[English](README.md) · **Tiếng Việt**

<p>
  <a href="#làm-được-gì">Làm được gì</a> ·
  <a href="#quy-trình">Quy trình</a> ·
  <a href="#cài-đặt">Cài đặt</a> ·
  <a href="#dùng">Cách dùng</a> ·
  <a href="#cần-biết">Cần biết</a>
</p>

<br />

<p>
  <img src="docs/images/board_3d.png" alt="Board 4 lớp do agent đi dây" height="340" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/images/board_thuc_te.png" alt="Board HAT gắn với Raspberry Pi 5 trong khung 3D" height="340" />
</p>

<sub><em>Board thật làm bằng quy trình này: HAT cho Raspberry Pi 5, 86 × 137 mm, 4 lớp, 328 linh kiện — sạc 2 pin, USB hub, màn hình, bàn phím, âm thanh.<br />Ảnh chụp từ khung 3D của EasyEDA Pro. Board này chưa được sản xuất.</em></sub>

</div>

<br />

> Bộ kỹ năng và công cụ giúp AI agent (Claude Code và các agent tương tự) đi trọn quy trình thiết kế PCB trong EasyEDA Pro: từ ý tưởng, sơ đồ, đặt linh kiện, đi dây thủ công, mô phỏng tới file Gerber. Agent tự quyết từng đường dây, chụp ảnh board để tự soi và tự sửa, rồi kiểm chứng bằng các phép kiểm tra độc lập.

## Làm được gì

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/heat.jpg" alt="Phân tích nhiệt độ" /><br />
      <strong>Nhiệt độ linh kiện</strong><br />
      <sub>Tính trực tiếp trên đồng thật của board</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/current.jpg" alt="Phân tích dòng điện và sụt áp" /><br />
      <strong>Dòng điện &amp; sụt áp</strong><br />
      <sub>Phát hiện đường nguồn yếu và via quá tải</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/section.jpg" alt="Kiểm tra va chạm 3D" /><br />
      <strong>Kiểm tra va chạm 3D</strong><br />
      <sub>So khớp Pi 5, vỏ máy, tản nhiệt qua file STEP</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/routing.jpg" alt="Đi dây 45 độ thủ công" /><br />
      <strong>Đi dây 45° thủ công</strong><br />
      <sub>Vùng đồng công suất, via tản nhiệt gọn gàng</sub>
    </td>
  </tr>
</table>

<br />

| Hạng mục | Khả năng |
| :--- | :--- |
| **Ưu tiên layout** | Vị trí, đồng, EMI/EMC, dòng, áp, nhiệt đứng trước mọi thứ khác: mỗi chip, cổng cắm, cuộn cảm, transistor đều phải có nhận xét viết ra từ ảnh chụp cận cảnh thật. |
| **Không cấn ngay từ lúc đặt** | Có bản đồ chiều cao còn trống dưới vỏ và trên thiết bị lắp cùng, lập trước khi đặt linh kiện; đặt xong thì kiểm tra va chạm 3D thật. |
| **Sơ đồ &amp; linh kiện** | Vẽ sơ đồ bằng code, chọn linh kiện LCSC còn nhiều hàng, tải và đọc datasheet. |
| **Kiểm tra độc lập** | DRC, ngắn/hở mạch ngay trên Gerber, đường hồi tiếp, cặp vi sai, trở kháng, ESD, khả năng sản xuất, tồn kho. |
| **Soát board có sẵn** | Kiểm tra bất kỳ board nào đang mở chỉ với một lệnh — kể cả board không làm bằng bộ này. |
| **Đa agent phản biện** | Lập đội agent đóng vai kĩ sư khó tính, soát độc lập rồi phản biện chéo nhau, qua nhiều đợt cho tới khi không còn lỗi quan trọng. |
| **Chạy tự động** | Từ một câu yêu cầu, agent tự đi hết các bước, tự biết bước nào phải làm lại sau khi sửa, có sao lưu và so sánh trước/sau. |
| **Chuẩn sản xuất** | Giữ đúng quy cách JLCPCB để không phát sinh phụ phí. |

## Quy trình

<div align="center">

`Ý tưởng` &nbsp;→&nbsp; `Sơ đồ & LCSC` &nbsp;→&nbsp; `Đặt linh kiện` &nbsp;→&nbsp; `Đi dây 45°` &nbsp;→&nbsp; `Mô phỏng & Soát lỗi` &nbsp;→&nbsp; `Gerber`

</div>

## Cài đặt

**Yêu cầu:** [EasyEDA Pro](https://easyeda.com/page/download) (`4.1+`) · [Python](https://www.python.org/downloads/) (`3.10+`) · [Claude Code](https://claude.com/claude-code)

Tải repo này về, giải nén rồi **bấm đúp vào `install.bat`**. Hoặc mở terminal trong thư mục repo và chạy:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

<details>
<summary>macOS / Linux</summary>

```sh
sh install.sh
```

<sub>Lưu ý: chưa thử trên hai hệ điều hành này.</sub>

</details>

## Dùng

1. Mở **EasyEDA Pro**.
2. Tạo một **thư mục trống** cho board và mở **Claude Code** trong đó.
3. Mô tả điều bạn muốn bằng lời:

| Mục tiêu | Ví dụ câu lệnh |
| :--- | :--- |
| **Thiết kế từ đầu** | *"Làm cho mình một board đồng hồ thông minh dùng ESP32, sạc USB-C, tự quyết hết và báo mình khi xong."* |
| **Soát board có sẵn** | *"Soát giúp mình board đang mở trong EasyEDA, đừng sửa gì, chỉ báo lỗi."* |
| **Sửa một chỗ** | *"Con U3 hết hàng rồi, tìm con khác thay giúp mình."* |
| **Có bị cấn không?** | *"Đây là file STEP của vỏ và Raspberry Pi, đặt linh kiện sao cho không cấn vào đâu nhé."* |
| **Đội agent phản biện** | *"Cho một đội agent chuyên gia PCB phản biện nhau về layout này."* |

> **Dùng agent khác?** Chỉ cần bảo agent đọc file [`AGENTS.md`](AGENTS.md).

## Cần biết

> [!IMPORTANT]
> - Kết quả mô phỏng là **tính toán, không phải đo thực tế**. Chỉ phòng thí nghiệm mới xác nhận được board có đạt EMC hay không.
> - Hãy **tự xem lại board trước khi đặt hàng**. Agent không tự đặt hàng hay thanh toán.
> - EasyEDA cập nhật thường xuyên; repo có lệnh tự kiểm tra tương thích và hướng dẫn thích ứng.
> - Repo này không phải sản phẩm chính thức của EasyEDA, JLCPCB hay LCSC.
