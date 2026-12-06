# 📖 CẨM NANG HƯỚNG DẪN SỬ DỤNG TOÀN DIỆN • FOCUS FLOW v2.3.1
> **Precision Desktop Study & Eye Care Tool • Chuẩn Thẩm Mỹ Lofi & Khoa Học 50/10**

Chào mừng bạn đến với **Focus Flow**! Đây là công cụ quản trị thời gian tập trung học tập sâu và bảo vệ mắt theo chu kỳ khoa học **Pomodoro 50/10**, thiết kế Native Desktop mượt mà với triết lý tối giản, không quảng cáo, hoạt động hoàn toàn offline và lưu trữ dữ liệu an toàn tại máy cá nhân.

---

## 📑 MỤC LỤC
1. [Cài Đặt, Khởi Động & Cập Nhật](#1-cài-đặt-khởi-động--cập-nhật)
2. [Ba Chế Độ Sử Dụng Chính](#2-ba-chế-độ-sử-dụng-chính)
3. [Hướng Dẫn Mini HUD (Thanh Ghim Nổi Góc Màn Hình)](#3-hướng-dẫn-mini-hud-thanh-ghim-nổi-góc-màn-hình)
4. [Bộ Sưu Tập Giao Diện & Tiếng Nền Lofi Offline](#4-bộ-sưu-tập-giao-diện--tiếng-nền-lofi-offline)
5. [Cơ Chế Giờ Nghỉ: Soft Break vs Hardcore Break](#5-cơ-chế-giờ-nghỉ-soft-break-vs-hardcore-break)
6. [Sổ Ý Tưởng (Brain Dump) & Micro-Checklist](#6-sổ-ý-tưởng-brain-dump--micro-checklist)
7. [Hàng Rào Chống Xao Nhãng & Tab Thống Kê Web/App](#7-hàng-rào-chống-xao-nhãng--tab-thống-kê-webapp)
8. [Khay Hệ Thống (System Tray), Khởi Động Cùng Windows & Nơi Lưu Dữ Liệu](#8-khay-hệ-thống-system-tray-khởi-động-cùng-windows--nơi-lưu-dữ-liệu)
9. [Bảng Phím Tắt Toàn Cục & Nội Bộ](#9-bảng-phím-tắt-toàn-cục--nội-bộ)

---

## 1. CÀI ĐẶT, KHỞI ĐỘNG & CẬP NHẬT

### Cách mở ứng dụng & Tạo biểu tượng Desktop:
- **Bản cài đặt (Setup `.exe`)**:
  - Cài đặt mặc định vào `%LOCALAPPDATA%\Programs\Focus Flow` (không yêu cầu quyền Administrator) và tự tạo shortcut trong Start Menu / Desktop.
- **Bản nén ZIP (`.exe` độc lập)**:
  - Giải nén thư mục bất kỳ rồi mở **`Focus Flow.exe`** hoặc nhấp đúp **`Chay_Focus_Flow.bat`** để gỡ cảnh báo SmartScreen (nếu có) và khởi chạy ứng dụng.
  - Nhấp đúp **`Tao_Shortcut_Desktop.bat`** bất cứ lúc nào để tạo lại biểu tượng Focus Flow ngoài Desktop.
- **Bản mã nguồn Python (cho nhà phát triển)**:
  - Chạy **`scripts/Chay_Pomodoro_Khong_Hien_Console.vbs`** (chạy ẩn không hiện cửa sổ đen) hoặc **`scripts/Chay_Pomodoro.bat`**. Cả hai script tự tìm `pythonw` / `pyw` hoặc `.venv` trên máy mà không phụ thuộc đường dẫn cố định.

### Cập nhật phiên bản mới:
- **Trong ứng dụng**: Vào **Tab Cài Đặt** ➔ **Thông Tin Phiên Bản & Cập Nhật** ➔ bấm **`Kiểm tra cập nhật`** để tải và cài bản mới từ GitHub Releases.
- **Bằng script 1-Click**: Chạy **`Cap_Nhat_Focus_Flow.bat`** trong thư mục ứng dụng. Trình cập nhật sẽ kiểm tra bản phát hành, tải về và xác minh hợp lệ trước khi thay thế tệp, đồng thời giữ nguyên toàn bộ cấu hình và lịch sử học tập của bạn.

### Thao tác điều khiển cơ bản:
- **Bắt đầu / Tạm dừng / Tiếp tục**: Bấm nút **`Bắt đầu ca học`** hoặc nhấn phím <kbd>Space</kbd>.
- **Đặt lại / Bỏ qua (Skip)**: Dùng nút **`Đặt lại`** hoặc **`Bỏ qua`** ngay dưới đồng hồ.
- **Di chuyển cửa sổ**: Kéo giữ chuột trái vào thanh tiêu đề trên cùng (Titlebar).

---

## 2. BA CHẾ ĐỘ SỬ DỤNG CHÍNH

Focus Flow hỗ trợ 3 chế độ tách biệt cho từng hoàn cảnh làm việc và thư giãn:

### 1. 🎓 Học Tập & Làm Việc (Study Focus Mode)
- Chọn ở thanh chuyển chế độ trên cùng của **Tab Bàn Học**.
- Áp dụng trọn vẹn chu trình kỷ luật: **Micro-Checklist** chia nhỏ đầu việc, **Hàng rào chống xao nhãng**, **Nhắc nhở giữa ca**, **Nhắc nhở kết thúc ca (trước 3 phút)** và **Thống kê Web/App**.
- Chọn nhanh thời lượng (`25'`, `45'`, `50'`, `90'`, `120'`) hoặc bấm **`Tùy chỉnh...`** để đặt số phút học, số phút nghỉ và **Mục tiêu số ca/ngày** (mặc định 3 ca).
- **Cảnh báo trước giờ nghỉ 60 giây**: Khi còn 60 giây cuối của ca làm việc (từ 5 phút trở lên), app hiển thị thông báo nhẹ kèm nút **`+5 phút`** để bạn gia hạn nhanh nếu đang cần hoàn thiện nốt công việc trước khi nghỉ.

### 2. 👁️ Bảo Vệ Mắt (50/10 + 20-20-20)
- Chọn nút **`Bảo Vệ Mắt`** trên thanh chuyển chế độ ở **Tab Bàn Học**.
- Dành cho lúc bạn đọc tài liệu, làm việc văn phòng hoặc dùng máy lâu nhưng **không muốn bị chặn web hay ép checklist**.
- Lưu preset thời gian làm việc/nghỉ mắt riêng biệt với chế độ Học Tập (mặc định **50 phút làm việc / 10 phút nghỉ mắt**).
- Khi đến giờ nghỉ, app nhắc thư giãn theo quy tắc **20-20-20** (*nhìn xa 6 mét trong 20 giây*), uống nước và vươn vai.

### 3. ☕ Giải Lao Tự Do (`F9`)
- Bấm biểu tượng tách cà phê trên thanh tiêu đề hoặc nhấn phím <kbd>F9</kbd>.
- Chọn nhanh **`30 Phút`** (Giải lao nhanh), **`60 Phút`** (Thư giãn / Nghe nhạc), **`90 Phút`** (Xem phim / Nghỉ ngơi) hoặc nhập thời gian tùy chọn (5–300 phút).
- Trong thời gian Giải lao tự do, Focus Flow **tạm ngưng giám sát xao nhãng**, **không cộng nhầm vào số ca học hay bảng tổng kết**, và chỉ rung chuông nhẹ nhàng nhắc bạn khi hết giờ.

---

## 3. HƯỚNG DẪN MINI HUD (THANH GHIM NỔI GÓC MÀN HÌNH)

Mini HUD là thanh nổi nhỏ gọn (Always-on-Top) giúp bạn theo dõi đồng hồ khi đang code, đọc PDF hay làm việc toàn màn hình.

### Cách bật / tắt Mini HUD:
- Nhấn phím <kbd>F8</kbd> hoặc <kbd>Ctrl + M</kbd> (khi cửa sổ app đang mở), hoặc dùng phím tắt toàn cục <kbd>Ctrl + Alt + M</kbd> từ bất kỳ ứng dụng nào.
- Nhấp đúp vào vùng trống trên thanh tiêu đề, hoặc bấm nút thu gọn Mini HUD trên thanh tiêu đề.
- Để phóng to lại cửa sổ chính: nhấp đúp vùng trống trên Mini HUD hoặc bấm nút phóng to `◱`.

### Các nút trên Mini HUD:
1. **Kéo thả tự do**: Giữ chuột trái kéo Mini HUD đến bất kỳ góc nào trên màn hình.
2. **Play / Pause (`▶` / `⏸`)**: Bắt đầu, tạm dừng hoặc tiếp tục đếm ngược.
3. **Ngôi sao (`★`)**: Đổi nhanh hiệu ứng động nền 60 FPS trực tiếp trên Mini HUD.
4. **Bỏ qua (`⏭`)**: Chuyển nhanh sang pha tiếp theo.
5. **Phóng to (`◱`) & Đóng (`✕`)**: Quay lại giao diện đầy đủ hoặc ẩn xuống khay hệ thống.
6. **Thanh tiến độ đáy**: Thu ngắn dần theo tiến độ thời gian còn lại.

---

## 4. BỘ SƯU TẬP GIAO DIỆN & TIẾNG NỀN LOFI OFFLINE

### 8 Không Gian Nghệ Thuật 60 FPS:
Bấm vào tên chủ đề ở chính giữa thanh tiêu đề (mặc định **`Biển Sao Đêm`**) hoặc vào **Tab Cài Đặt** ➔ **`Mở Bộ Sưu Tập`** để chọn nhanh:
1. 🌌 **Biển Sao Đêm** — Vũ trụ sâu • Lam ngọc
2. 🏮 **Đèn Trời Hoa Đăng** — Lễ hội ấm áp • Hổ phách
3. 🌸 **Hoa Anh Đào** — Gió xuân Lofi • Hồng đào
4. 🔥 **Bếp Lửa Ấm Áp** — Lò sưởi Lofi • Gỗ trầm
5. ⚡ **Mưa Laser Cyber** — Neon tương lai • OLED Đen
6. 🌲 **Cực Quang Zen** — Rừng thông • Xanh ngọc
7. ❄️ **Bão Tuyết Pha Lê** — Mùa đông • Pha lê băng
8. 👾 **Vũ Trụ 8-Bit Pixel** — Arcade hoài niệm • Tím vàng

### Thanh Tiếng Nền Lofi Offline (Tab Bàn Học):
Ngay dưới hàng nút điều khiển ở **Tab Bàn Học**, thanh **Tiếng Nền** cho phép phát âm thanh Lofi tích hợp sẵn (không cần mạng):
- 🌧️ **Mưa** | 📻 **Đĩa than** | 🔥 **Lò sưởi**
- Có nút tắt/bật tiếng nhanh và thanh trượt chỉnh âm lượng riêng; lựa chọn âm thanh nền và âm lượng được tự động lưu lại.
- Để chỉnh âm lượng chuông báo hết ca/hết giờ nghỉ hoặc bật/tắt âm thanh toàn ứng dụng, vào **Tab Cài Đặt** ➔ **Âm Thanh & Chuông Báo**.

---

## 5. CƠ CHẾ GIỜ NGHỈ: SOFT BREAK VS HARDCORE BREAK

Trong **Tab Cài Đặt**, bạn có thể chọn **Cơ Chế Nhắc Nghỉ Khi Hết Giờ** (`Toàn Màn Hình Nghỉ Ngơi`, `Tắt Màn Hình Máy Tính`, hoặc `Khóa Màn Hình Win+L`) và mức độ kỷ luật khi nghỉ:

- **Soft Break (Mặc định — Khuyên dùng hằng ngày)**:
  - Hiển thị không gian nghỉ Zen dịu mắt và đếm ngược giờ nghỉ đồng bộ trên **toàn bộ các màn hình** đang kết nối.
  - Có sẵn nút **`Nghỉ thêm 5 phút`** và nút thoát nhanh 1-click **`Vào ca tiếp theo`** khi bạn cần xử lý việc gấp hoặc đang họp trực tuyến.
- **Hardcore Break (Tùy chọn `Chế độ Kỷ luật thép khi nghỉ` trong Tab Cài Đặt)**:
  - Phủ đen toàn bộ các màn hình đang dùng và **ẩn nút thoát nhanh 1-click**.
  - Khóa các đường thoát ngang (`Alt+F4`, `F8`, `F9`). Để kết thúc sớm trong trường hợp khẩn cấp, bạn cần nhấn và giữ liên tục nút **`Mở khóa khẩn cấp (Giữ 3s)`**.

> 💡 Bạn cũng có thể bật tùy chọn **Tự động vào ca mới sau khi nghỉ** (`auto_loop`) hoặc **Hiện bảng đúc kết cuối ca** trong **Tab Cài Đặt** theo thói quen cá nhân.

---

## 6. SỔ Ý TƯỞNG (BRAIN DUMP) & MICRO-CHECKLIST

### 💡 Sổ Ý Tưởng (Brain Dump) — Chuyển 1-Click Sang Checklist
Khi đang tập trung mà nảy ra suy nghĩ bất chợt (*"Nhắn tin cho bạn A"*, *"Kiểm tra lại mục 2"*), đừng mở điện thoại hay tab mới:
- Nhấn phím tắt toàn cục <kbd>Ctrl + Alt + D</kbd> (từ bất kỳ ứng dụng nào) hoặc <kbd>Ctrl + Shift + D</kbd> (khi đang mở Focus Flow) để nhảy thẳng vào ô nhập của **Tab Sổ Ý Tưởng**.
- Gõ nhanh ý tưởng rồi nhấn <kbd>Enter</kbd> để lưu lại và quay ngay về việc đang làm.
- Trên mỗi ghi chú trong **Sổ Ý Tưởng**, bấm nút **`→ Checklist`** để đẩy ngay ý tưởng đó thành một mục tiêu trong **Micro-Checklist** ở Tab Bàn Học chỉ với 1 click.

### 📝 Micro-Checklist (Mục Tiêu Bước Nhỏ)
- Nằm ngay trên **Tab Bàn Học**, hỗ trợ nhập nhanh bằng <kbd>Enter</kbd>, chọn làm mục tiêu trọng tâm, tự động ghi nhận thời gian thực tế bạn dành cho từng đầu việc, và lưu/nạp nhanh từ **`Mẫu`** mục tiêu cá nhân.

---

## 7. HÀNG RÀO CHỐNG XAO NHÃNG & TAB THỐNG KÊ WEB/APP

### Hàng Rào Chống Xao Nhãng Thông Minh:
- Tự nhận diện phần mềm & website bạn đang mở trong ca học. Nếu mở trang giải trí (Facebook, TikTok, YouTube giải trí, game...), app chờ hết **thời gian đệm (3s / 5s / 10s, mặc định 5s — chỉnh trong Cài Đặt)** rồi mới hiện nhắc nhở chánh niệm để tránh báo nhầm khi bạn chỉ lướt qua chuyển tab.
- Hỗ trợ tùy chọn **Tự bật cửa sổ khi phát hiện xao nhãng** trong Cài Đặt (có thể tắt nếu không muốn app giành tiêu điểm màn hình).
- **Học trên YouTube / Facebook**: Bật nút **`YouTube/FB học bài`** trên Tab Bàn Học (hoặc Tab Thống Kê), bấm **`Tôi đang học bài`** ngay trên hàng rào nhắc nhở, hoặc thêm từ khóa riêng tại mục **Từ Khóa Học Tập Trên YouTube / Web** trong Cài Đặt.
- Khi cần thư giãn ngắn giữa chừng, bạn có thể bấm **`Mở giải trí tạm (2 phút)`** hoặc **`Mở tạm 5 phút`** ngay trên hộp thoại nhắc nhở.

### Tab Thống Kê Web/App:
- Xem phân bổ thời gian (**Học Tập Sâu**, **Học Trực Tuyến**, **Xao Nhãng**) theo **Ca hiện tại**, **Theo từng ca** hoặc **Tổng cả ngày** kèm biểu đồ **Hiệu suất 7 ngày gần nhất** và **Thời gian mục tiêu**.
- Nhấp vào nhãn phân loại bên cạnh từng web/ứng dụng (được tách gọn theo tên app hoặc trang web chính) để đổi lại nhóm Học tập / Xao nhãng nếu muốn, hoặc bấm **`Sao chép`** để copy báo cáo đúng theo phạm vi đang xem.

---

## 8. KHAY HỆ THỐNG (SYSTEM TRAY), KHỞI ĐỘNG CÙNG WINDOWS & NƠI LƯU DỮ LIỆU

- **Thu xuống khay hệ thống (System Tray)**: Mặc định bật trong Tab Cài Đặt. Khi bấm nút đóng `X`, Focus Flow thu gọn về biểu tượng ở góc phải Taskbar để tiếp tục chạy nhẹ nhàng (rất tiện cho chế độ Bảo Vệ Mắt hoặc Global Hotkeys).
  - Nhấp đúp vào biểu tượng khay hệ thống để mở lại cửa sổ.
  - Chuột phải vào biểu tượng khay để chọn nhanh: **`Mở Focus Flow`**, **`Tạm dừng / Tiếp tục`**, **`Thu gọn Mini HUD`**, hoặc **`Thoát hoàn toàn`**.
- **Khởi động cùng Windows**: Bật trong Tab Cài Đặt để Focus Flow tự động khởi động cùng hệ thống (lưu trong Registry của tài khoản người dùng hiện tại, không cần quyền Admin).
- **Lưu trữ dữ liệu an toàn**: Toàn bộ cấu hình, checklist, ghi chú Sổ Ý Tưởng, lịch sử học tập và file nhật ký lỗi (`logs\app.log`) được lưu an toàn tại **`%LOCALAPPDATA%\FocusFlow\`** (`config.json` + bản sao lưu tự động `config.json.bak`). Dữ liệu của bạn được bảo toàn khi cập nhật ứng dụng hoặc cài ở thư mục hệ thống.

---

## 9. BẢNG PHÍM TẮT TOÀN CỤC & NỘI BỘ

### Phím tắt toàn cục Windows (dùng được ngay cả khi đang ở app khác):
*(Có thể bật/tắt trong Tab Cài Đặt)*

| Phím tắt | Chức năng |
| :--- | :--- |
| <kbd>Ctrl + Alt + Space</kbd> | Bắt đầu / Tạm dừng / Tiếp tục đồng hồ |
| <kbd>Ctrl + Alt + M</kbd> | Bật / Tắt thanh Mini HUD nổi góc màn hình |
| <kbd>Ctrl + Alt + D</kbd> | Mở nhanh Focus Flow và trỏ sẵn vào ô nhập **Sổ Ý Tưởng (Brain Dump)** |

### Phím tắt nội bộ (khi cửa sổ Focus Flow đang được chọn):

| Phím tắt | Chức năng |
| :--- | :--- |
| <kbd>Space</kbd> | Bắt đầu ca học / Tạm dừng / Tiếp tục đếm ngược |
| <kbd>F8</kbd> hoặc <kbd>Ctrl + M</kbd> | Bật / Tắt thanh Mini HUD *(khóa khi đang trong giờ nghỉ)* |
| <kbd>F9</kbd> | Mở nhanh menu **Hẹn giờ Giải lao tự do** *(khóa khi đang trong giờ nghỉ)* |
| <kbd>Ctrl + Shift + D</kbd> | Chuyển nhanh sang **Tab Sổ Ý Tưởng** và đặt con trỏ vào ô ghi nhanh |
| <kbd>Enter</kbd> | Thêm nhanh mục tiêu bước nhỏ / ghi chú Sổ Ý Tưởng |
| Nhấp đúp thanh tiêu đề | Chuyển đổi nhanh giữa Cửa sổ chính và Mini HUD |

---

> 💡 **Gợi ý thiết lập hiệu quả**: Dùng preset **`50/10'`**, bật **Hàng rào nhắc nhở (đệm 5 giây)**, giữ **Soft Break** cho làm việc hằng ngày (hoặc bật **Hardcore Break** khi cần kỷ luật cao), rồi nhấn <kbd>Ctrl + Alt + M</kbd> thu gọn thành **Mini HUD** ở góc màn hình. Khi nảy ra việc vặt, nhấn <kbd>Ctrl + Alt + D</kbd> ghi nhanh rồi quay lại làm việc ngay!
