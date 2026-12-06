# BÁO CÁO TỔNG KIỂM TRA TOÀN DIỆN FOCUS FLOW (READ-ONLY AUDIT)

> **Phạm vi kiểm tra:** Toàn bộ mã nguồn Python (`main.py`, `src/*.py`), giao diện & cầu nối JS (`web/index.html`), cấu hình (`config.json`), tài liệu (`README.md`, `docs/Huong_Dan_Su_Dung.md`, `docs/Bao_Cao_Kiem_Thu_Loi_Vat.md`) và bộ đóng gói/cập nhật (`Focus Flow.spec`, `installer.iss`, `Cap_Nhat_Focus_Flow.bat`, `scripts/*`, `dist/Focus Flow/*`).
>
> **Phương pháp:** Kiểm tra tĩnh 4 góc độ song song (Logic/Hệ thống Windows, UI/UX & JS↔Python, Feature Fit, Edge-Case & Hồi quy) và phản biện chéo 100% đối chiếu trực tiếp mã nguồn để loại bỏ cảnh báo sai (false positive) và gộp trùng lặp. **Không chỉnh sửa mã nguồn hay `config.json` trong đợt kiểm tra này.**

---

## Phần 1: Bảng tóm tắt nhanh theo mức độ ưu tiên

Sau khi gộp trùng lặp và phản biện chéo từ 4 báo cáo thành phần, tổng cộng có **33 vấn đề kỹ thuật đã xác minh**:

| Mức độ | Ý nghĩa | Số lượng | Mã lỗi |
| :--- | :--- | :---: | :--- |
| **P0** | Lỗi nghiêm trọng / mất dữ liệu / hỏng cập nhật / vượt khóa / giết nhầm tiến trình | **4** | `F-01` → `F-04` |
| **P1** | Lỗi logic, đồng bộ, luồng nền, Win32, bảo mật XSS, đóng gói, layout/UI rõ rệt | **17** | `F-05` → `F-21` |
| **P2** | Lỗi vặt, hiển thị, độ tương phản, cuộn trang, logging & edge-case phụ | **10** | `F-22` → `F-31` |
| **P3** | Code chết / module dư thừa / cải tiến nhỏ | **2** | `F-32` → `F-33` |

### Danh sách tóm tắt toàn bộ 33 lỗi đã xác minh

#### P0 — Lỗi nghiêm trọng / mất dữ liệu / hỏng cập nhật / vượt khóa
| ID | Tiêu đề | Khu vực | Vị trí chính (`file:line`) | Tác động chính |
| :--- | :--- | :--- | :--- | :--- |
| **F-01** | Mất dữ liệu `config.json`: ghi đè chéo `daily_usage`, fallback non-atomic & nuốt lỗi JSON | Backend / Config | [src/config_manager.py:34-70](file:///d:/Daily/Tool/src/config_manager.py#L34-L70), [main.py:259, 493, 575](file:///d:/Daily/Tool/main.py#L259), [src/distraction_monitor.py:270-290](file:///d:/Daily/Tool/src/distraction_monitor.py#L270-L290) | Xóa sạch `daily_usage`, mất cấu hình/lịch sử nếu file lỗi nhẹ hoặc bị tắt ngang |
| **F-02** | `Cap_Nhat_Focus_Flow.bat` bỏ qua mọi lỗi tải/copy & sai script đóng gói `scripts/`/`dist/` | Update / Packaging | [Cap_Nhat_Focus_Flow.bat:59-109](file:///d:/Daily/Tool/Cap_Nhat_Focus_Flow.bat#L59-L109), [scripts/Build_FocusFlow.bat:16-20](file:///d:/Daily/Tool/scripts/Build_FocusFlow.bat#L16-L20), [dist/Focus Flow/Chay_Focus_Flow.bat:6-11](file:///d:/Daily/Tool/dist/Focus%20Flow/Chay_Focus_Flow.bat#L6-L11) | Kill app rồi báo "Thành công" dù mất mạng/hỏng zip/thiếu quyền ghi; launcher bản `dist` trỏ nhầm `..\main.py` |
| **F-03** | Phá khóa Hardcore Break & vỡ luồng nghỉ bằng `F8` / `F9` | UI / State / Break | [main.py:474-488, 781-801, 903-913](file:///d:/Daily/Tool/main.py#L781-L801), [web/index.html:152, 2371, 2772, 6865-6870](file:///d:/Daily/Tool/web/index.html#L6865-L6870) | `F9` mở modal đè lên Break để thoát khóa; `F8` làm ẩn màn hình nghỉ Zen và kéo giãn Mini HUD toàn màn hình |
| **F-04** | `manage_single_instance()` giết mù PID cũ & `on_close()` chạy đúp | Hệ thống / Lifecycle | [main.py:150, 184-201, 1136-1156, 1367](file:///d:/Daily/Tool/main.py#L184-L201) | Có thể giết nhầm phần mềm khác nếu Windows cấp lại PID sau crash/reboot; giết ngang mất tối đa 15s dữ liệu |

#### P1 — Lỗi logic, Win32, đóng gói, XSS & UI/UX rõ rệt
| ID | Tiêu đề | Khu vực | Vị trí chính (`file:line`) | Tác động chính |
| :--- | :--- | :--- | :--- | :--- |
| **F-05** | Race / Double-click ở `_on_break_finished()`, `skip_phase()`, modal 20s/15s & phím `Space` | State / UI Bridge | [main.py:685-707, 855-895](file:///d:/Daily/Tool/main.py#L855-L895), [web/index.html:6627, 6852, 8528-8614](file:///d:/Daily/Tool/web/index.html#L8528-L8614) | Nhảy cóc `current_session` 2 lần, đẻ trùng `_watchdog_loop`, tự giật vào Break sau 20s |
| **F-06** | `_timer_loop()` thiếu `_state_lock` & `start_timer()` khi `_reflection_pending=True` lặp ca học | State / Thread | [main.py:507-592, 633-650, 709-739](file:///d:/Daily/Tool/main.py#L633-L650) | Có thể bắt đầu Focus từ `0s` và kích hoạt `_on_focus_finished()` lần 2 |
| **F-07** | `apply_preset()`, `set_custom_timer()`, `extend_eyecare_work()` lệch phiên, nudge & monitor | State / Logic | [main.py:461-488, 595-608, 1320-1336, 1380-1386](file:///d:/Daily/Tool/main.py#L1320-L1336), [web/index.html:6880-6921, 7280](file:///d:/Daily/Tool/web/index.html#L6880-L6921) | Hủy ngang ca Focus không cảnh báo, dồn tracking sang ca sau, cộng đúp `completed_today` |
| **F-08** | `DistractionMonitor` race sinh 2 `_worker_loop`, xóa `allowed_hwnds` khi Resume & thiếu `_data_lock` | Thread / Monitor | [src/distraction_monitor.py:177-190, 229-233, 408-414, 553-555](file:///d:/Daily/Tool/src/distraction_monitor.py#L177-L190) | Đếm x2 thời gian khi Pause/Resume nhanh; mất quyền cho phép cửa sổ tạm; nguy cơ `RuntimeError` |
| **F-09** | Trôi timer tích lũy & Sleep/Hibernate đóng băng đồng hồ nhưng cộng thời gian ngủ vào AFK | Timer / Power | [main.py:63-74, 507-592, 1113-1122](file:///d:/Daily/Tool/main.py#L507-L592) | Đồng hồ chạy chậm; Break kẹt nguyên 10p sau Sleep; trừ oan phút học thật trước khi gập máy |
| **F-10** | Thiếu `ctypes` `argtypes`/`restype` & `.ToInt32()` cắt 64-bit HANDLE, leak handle mỗi giây | Win32 / Resource | [main.py:80-82, 339, 621, 829, 939](file:///d:/Daily/Tool/main.py#L80-L82), [src/distraction_monitor.py:53, 84-92](file:///d:/Daily/Tool/src/distraction_monitor.py#L84-L92) | Rò rỉ `HDESK`/`HANDLE` mỗi giây trên Windows 64-bit, có thể gây `OverflowException` |
| **F-11** | Sai đường dẫn `_internal/sounds` ở PyInstaller 6 & crash `PermissionError` khi thiếu Admin | Packaging / Path | [src/sound_manager.py:7-28](file:///d:/Daily/Tool/src/sound_manager.py#L7-L28), [src/config_manager.py:8-13](file:///d:/Daily/Tool/src/config_manager.py#L8-L13), [main.py:150](file:///d:/Daily/Tool/main.py#L150) | Không thấy sound đóng gói; crash startup hoặc mất sạch dữ liệu nếu cài vào `Program Files` |
| **F-12** | Lỗi In-App Auto-Updater: `BadZipFile`, kẹt modal do escape `\`, quên lưu stats, flags Win32 sai | Auto-update | [main.py:127-131, 977-1111](file:///d:/Daily/Tool/main.py#L977-L1111), [web/index.html:12788-12933](file:///d:/Daily/Tool/web/index.html#L12788-L12933) | Kẹt cứng modal loading không đóng được khi lỗi path; mất 15s stats cuối; hỏng khi thiếu asset `.zip` |
| **F-13** | Qua nửa đêm `00:00` xóa sạch tracking ca đang học | Logic / Date | [main.py:515-528](file:///d:/Daily/Tool/main.py#L515-L528), [src/distraction_monitor.py:149-162](file:///d:/Daily/Tool/src/distraction_monitor.py#L149-L162) | Ca học qua 00:00 bị xóa trắng toàn bộ dữ liệu theo dõi trước nửa đêm |
| **F-14** | `Alt+F4` thoát app tức thì trong `STATE_BREAK` | Break / Lifecycle | [main.py:318-322, 1136-1156, 1456-1472](file:///d:/Daily/Tool/main.py#L1136-L1156) | Lách khóa nghỉ Hardcore chỉ bằng `Alt+F4`, không lưu trạng thái ca dở |
| **F-15** | XSS / HTML attribute injection qua `escapeUpdateHtml()` thiếu `"` và `'` | Security / DOM | [web/index.html:7790, 7855, 12686-12689](file:///d:/Daily/Tool/web/index.html#L12686-L12689) | Tiêu đề cửa sổ/web hoặc text checklist chứa `"` có thể thoát thuộc tính `title="..."` và chạy JS |
| **F-16** | Thứ tự `z-index` sai giữa Toast, Theme Popover & các Modal/Overlay | UI / Z-index | [web/index.html:2341, 2371, 2772, 3082, 3113, 4453](file:///d:/Daily/Tool/web/index.html#L2341) | Toast bị backdrop modal che mất; Theme Popover & modal cũ đè lên màn hình nghỉ/cảnh báo |
| **F-17** | Overlay toàn màn hình & Theme Popover thiếu `overflow-y: auto` | UI / DPI 125-150% | [web/index.html:100, 2766-2783, 3077-3124, 4440-4463](file:///d:/Daily/Tool/web/index.html#L2766-L2783) | Mất nút `Mở khóa khẩn cấp`, `Nghỉ mắt ngay`, 2 card theme cuối ở màn hình DPI cao/cửa sổ thấp |
| **F-18** | Tràn layout ngang ở `#tab-study` (520px) & `min_size=(240, 75)` cho cửa sổ Full | UI / Responsive | [main.py:1460-1463](file:///d:/Daily/Tool/main.py#L1460-L1463), [web/index.html:765-793, 1182-1343, 1473-1485](file:///d:/Daily/Tool/web/index.html#L765-L793) | Bật `YouTube/FB học bài` làm tràn hàng nút; kéo nhỏ cửa sổ cắt mất nút đóng & tab |
| **F-19** | Lệch đồng bộ JS↔Python: Movie/Leisure rơi vào Study Reflection, Audio unmute chết, lệch Pills & YouTube | UI ↔ Backend Sync | [main.py:477, 724-779, 1320-1327](file:///d:/Daily/Tool/main.py#L776-L779), [web/index.html:5704, 6736, 7264-7309, 8670, 10679](file:///d:/Daily/Tool/web/index.html#L10679) | Chạy "Giải lao tự do" xong bị cộng thành ca học & ép Reflection; bấm Unmute không phát lại nhạc |
| **F-20** | Nút 1-click `"Vào ca tiếp theo"` vô hiệu hóa nút `"Mở khóa khẩn cấp (Giữ 3s)"` | UI / UX Break | [web/index.html:6622-6643, 8420-8446](file:///d:/Daily/Tool/web/index.html#L6622-L6643), [main.py:1370-1371](file:///d:/Daily/Tool/main.py#L1370-L1371) | Hai nút khác hoàn toàn mô tả ma sát nhưng gọi chung một hàm backend thoát break ngay lập tức |
| **F-21** | Nghỉ Fullscreen chỉ che 1 màn hình, bỏ trống màn hình phụ | Multi-monitor | [main.py:789-801, 838-843](file:///d:/Daily/Tool/main.py#L789-L843) | Màn hình phụ vẫn sáng; click sang màn hình phụ gây watchdog giật focus liên tục mỗi 1s |

#### P2 — Lỗi vặt, hiển thị & độ ổn định phụ
| ID | Tiêu đề | Khu vực | Vị trí chính (`file:line`) | Tác động chính |
| :--- | :--- | :--- | :--- | :--- |
| **F-22** | `Api.submit_reflection()` vứt bỏ hoàn toàn rating & nội dung ghi chú | Feature / Data | [main.py:1373-1374](file:///d:/Daily/Tool/main.py#L1373-L1374), [web/index.html:6648-6677, 8548-8555](file:///d:/Daily/Tool/web/index.html#L8548-L8555) | Người dùng gõ đúc kết cuối ca rồi bấm Lưu nhưng dữ liệu biến mất hoàn toàn |
| **F-23** | Config `auto_loop` chết (`auto_start_next_focus`) & `toggle_pause`/`reset_timer` quên dọn flag phụ | State / Config | [src/config_manager.py:23](file:///d:/Daily/Tool/src/config_manager.py#L23), [main.py:589, 662-683, 885](file:///d:/Daily/Tool/main.py#L885), [web/index.html:8761-8767](file:///d:/Daily/Tool/web/index.html#L8761-L8767) | Tự động vòng lặp không chạy; `idlePausedFlag` kẹt `true` khi resume từ Mini HUD |
| **F-24** | `_worker_loop` drift + dùng `time.time()` nhạy cảm lùi giờ + `adjust_idle_seconds` trừ dồn 1 key | Timer / Monitor | [src/distraction_monitor.py:408-414, 537, 552, 838-851](file:///d:/Daily/Tool/src/distraction_monitor.py#L408-L414), [main.py:555, 574, 815](file:///d:/Daily/Tool/main.py#L555) | Thống kê hụt giây; đổi giờ lùi làm treo auto-save & cooldown suốt thời gian lùi |
| **F-25** | ~60 khối `except Exception: pass` nuốt lỗi im lặng & thiếu file logging | Diagnostics | [main.py](file:///d:/Daily/Tool/main.py), [src/*.py](file:///d:/Daily/Tool/src/config_manager.py), [Focus Flow.spec:38](file:///d:/Daily/Tool/Focus%20Flow.spec#L38) | Khi bản `.exe` (`console=False`) gặp lỗi, không có log để chẩn đoán |
| **F-26** | `HWND_BROADCAST` khi tắt màn hình, `waveOutSetVolume(0)` lệch thiết bị & `sound_enabled` chết | System / Audio | [src/system_actions.py:19, 23](file:///d:/Daily/Tool/src/system_actions.py#L19), [src/sound_manager.py:55-89](file:///d:/Daily/Tool/src/sound_manager.py#L55-L89), [src/config_manager.py:19](file:///d:/Daily/Tool/src/config_manager.py#L19) | Broadcast `SC_MONITORPOWER` tới mọi app; kéo âm lượng chuông về 0% vẫn có thể kêu beep/Lofi |
| **F-27** | Keyword học 1 ký tự vô hiệu hóa bộ lọc & chuỗi dài tràn BrainDump (thiếu Lock) | Input / Toolkit | [src/distraction_monitor.py:438-443](file:///d:/Daily/Tool/src/distraction_monitor.py#L438-L443), [src/productivity_toolkit.py:247-298](file:///d:/Daily/Tool/src/productivity_toolkit.py#L247-L298), [web/index.html:2156-2162](file:///d:/Daily/Tool/web/index.html#L2156-L2162) | Gõ từ khóa `a` hoặc `-` biến mọi web giải trí thành học tập; URL dài che nút xóa BrainDump |
| **F-28** | Thiếu `min-height: 0` (hỏng scroll Tab 2/4) & ép `520x720` tràn DPI cao / mất cửa sổ khi rút màn hình | UI / Display | [main.py:869, 950](file:///d:/Daily/Tool/main.py#L869), [web/index.html:261, 1378-1405, 1785-2231](file:///d:/Daily/Tool/web/index.html#L1378-L1405) | Scroll đẩy trôi ô nhập Tab 2; ép 720px chui xuống dưới taskbar ở laptop 1366×768 DPI 125-150% |
| **F-29** | Tab 3 Analytics chớp sai dữ liệu hôm nay, thiếu Loading/Error state & Copy sai phạm vi | UI / Analytics | [web/index.html:7430-7466, 7628-7680, 7755-7768, 8905](file:///d:/Daily/Tool/web/index.html#L7628-L7680) | Bấm ngày cũ bị chớp số liệu hôm nay; biểu đồ 0 phút không có empty state |
| **F-30** | Xóa hết 1-click không xác nhận, lệch `idx`, toast sai ở `addBreakMinutes`, `currentTab` chưa khai báo, hồi quy `setTargetSessions` | UI / JS Bugs | [web/index.html:5823, 5893, 7094, 8349, 8438-8442, 8679-8691, 12775](file:///d:/Daily/Tool/web/index.html#L8349), [main.py:1388-1395](file:///d:/Daily/Tool/main.py#L1388-L1395) | Mất checklist/note chỉ với 1 click nhầm; footer Tab 3 tự reset sau 1s; mất nút chọn số ca ở Custom modal |
| **F-31** | Độ tương phản chữ dưới WCAG AA & làm mờ quá mức `opacity: 0.35` khi đếm giờ | UI / Contrast | [web/index.html:58, 1618, 3143, 4708-4722](file:///d:/Daily/Tool/web/index.html#L58) | Chữ gợi ý & checklist rất khó đọc trên nền tối khi đang chạy Focus |

#### P3 — Code chết & cải tiến nhỏ
| ID | Tiêu đề | Khu vực | Vị trí chính (`file:line`) | Tác động chính |
| :--- | :--- | :--- | :--- | :--- |
| **F-32** | Module Tkinter thừa (`focus_spotlight.py`, `rest_overlay.py`, `purity_report.py`, `trap_notebook.py`) & modal `#purityReportModal` chết | Dead Code | [src/focus_spotlight.py](file:///d:/Daily/Tool/src/focus_spotlight.py), [src/rest_overlay.py](file:///d:/Daily/Tool/src/rest_overlay.py), [src/purity_report.py](file:///d:/Daily/Tool/src/purity_report.py), [src/trap_notebook.py](file:///d:/Daily/Tool/src/trap_notebook.py), [web/index.html:6201-6255](file:///d:/Daily/Tool/web/index.html#L6201-L6255) | Phình kích thước gói PYZ, gây nhiễu bảo trì (bên trong các file này còn chứa bug riêng nhưng không được gọi từ UI) |
| **F-33** | Lỗi nhỏ lẻ: `HICON` leak 1 lần lúc startup, `DEFAULT_CONFIG.copy()` shallow / `daily_history: null`, `stroke-dasharray: 480` vs `477.52`, nhãn `"1 phút"` khi AFK 15s, `ctx.resume()` thiếu `.catch()` | Minor | [main.py:168-181, 277-278](file:///d:/Daily/Tool/main.py#L168-L181), [src/config_manager.py:38-46](file:///d:/Daily/Tool/src/config_manager.py#L38-L46), [web/index.html:1574, 8154, 8772, 9028](file:///d:/Daily/Tool/web/index.html#L9028) | Ít gặp hoặc tác động thẩm mỹ/nhỏ (có thể crash nếu user sửa tay `daily_history: null`) |

> **Ghi chú lọc cảnh báo sai (False Positives & Hạ mức qua phản biện chéo):**
> - Các lỗi crash cross-thread / sai DPI / multi-monitor trong `FocusSpotlight` (`main.py:896-901`, `src/focus_spotlight.py`), `RestOverlay` (`src/rest_overlay.py`), và thiếu HTML escape trong `renderPurityModalContent()` (`web/index.html:7370-7405`) được hạ từ P1 xuống **F-32 [P3]** vì đã xác minh **không có đường gọi nào từ UI hiện tại** (`F9` đã gán cho `openLeisureModal`, `rest_overlay.py` không được import, `openPurityReportModal` chuyển hướng sang Tab 3). *(Riêng lỗi attribute XSS trong `createBreakdownRow` & `renderGoalsBreakdown` là kích hoạt được từ dữ liệu thật → giữ ở **F-15 [P1]**).*
> - Kiểm tra `window.lastStatus` trong `toggleTheme()` (`web/index.html:10636`) và `applyThemePreset()` (`12488`) không ảnh hưởng thực tế vì `toggleTheme()` là dead code còn `applyThemePreset()` chỉ chạy 1 lần lúc `DOMContentLoaded` ở trạng thái `IDLE`; chỉ `toggleAmbientMute()` (`10679`) gây lỗi thực tế → giữ ở **F-19 [P1]**.
> - `HICON` leak trong `apply_app_icon()` (`main.py:168-181`) chỉ xảy ra 1 lần lúc khởi động nên hạ từ P1 xuống **F-33 [P3]** (khác với `OpenInputDesktop`/`OpenProcess` rò mỗi giây ở **F-10 [P1]**).

---

## Phần 2: Chi tiết lỗi logic, UI & lỗi vặt

### 2.1. Kiểm tra hồi quy từ `docs/Bao_Cao_Kiem_Thu_Loi_Vat.md`

| Hạng mục trong báo cáo cũ | Trạng thái hiện tại | Bằng chứng xác minh |
| :--- | :--- | :--- |
| **Nâng cấp Nghỉ Mắt 50/10** (`turnoff` ↔ `screen_off`, đếm 15s, daemon thread) | **Đã sửa (cơ bản ổn)** | [main.py:264-266, 804-807, 1338-1342](file:///d:/Daily/Tool/main.py#L264-L266), [src/system_actions.py:12-40](file:///d:/Daily/Tool/src/system_actions.py#L12-L40), [web/index.html:8563-8614](file:///d:/Daily/Tool/web/index.html#L8563-L8614). *(Vẫn còn race nếu bấm nhanh lúc hết 15s — xem F-05)*. |
| **STT 1 — Bàn xoay đĩa than Lofi** | **Đã sửa** | [web/index.html:5749, 8124-8150](file:///d:/Daily/Tool/web/index.html#L8124-L8150) đã đồng bộ `.spinning`, `.playing`, `vinylClockDigits`, `vinylProgressArc`. |
| **STT 2 — Âm thanh nền Lofi** | **Chưa triệt để** | `selectAmbientSound()` (`10642`) đã bỏ `window.lastStatus`, nhưng `toggleAmbientMute()` ([web/index.html:10679](file:///d:/Daily/Tool/web/index.html#L10679)) vẫn check `window.lastStatus` (`undefined`) → unmute giữa ca học không phát lại nhạc (**F-19**). |
| **STT 3 — Sổ Ý Tưởng (Tab 2)** | **Đã sửa** | [src/productivity_toolkit.py:256](file:///d:/Daily/Tool/src/productivity_toolkit.py#L256) (`insert(0, ...)`) đã khớp `unshift()` ở [web/index.html:7498, 7511](file:///d:/Daily/Tool/web/index.html#L7511). |
| **STT 4 — Cài đặt Kỷ luật (Tab 4)** | **Đã sửa** | [web/index.html:8696](file:///d:/Daily/Tool/web/index.html#L8696) kiểm tra `mode === "turnoff" || mode === "screen_off"`. |
| **STT 5 — Hẹn giờ Custom chọn số ca mục tiêu** | **ĐÃ HỒI QUY (Regression)** | `#customTimerModal` ([web/index.html:6258-6302](file:///d:/Daily/Tool/web/index.html#L6258-L6302)) bị mất hàng nút `#modalTarget1..4, #modalTarget0` dù `setTargetSessions()` (`8680-8687`) vẫn query chúng (**F-30**). |
| **STT 6 — Hàng rào xao nhãng (Friction)** | **Đã sửa** | `hideFrictionBarrier()` ([web/index.html:8661-8665](file:///d:/Daily/Tool/web/index.html#L8661-L8665)) đã gọi `clearInterval(frictionTimer)`. |

---

### 2.2. Chi tiết các lỗi mức P0

#### F-01 [P0] Mất dữ liệu `config.json`: ghi đè chéo `daily_usage`, fallback non-atomic & nuốt lỗi parse
- **Bằng chứng:** [src/config_manager.py:34-70](file:///d:/Daily/Tool/src/config_manager.py#L34-L70) (`load_config`, `_write_config_unlocked`, `save_config`), [main.py:259, 490-494, 574-575, 738](file:///d:/Daily/Tool/main.py#L490-L494), [src/distraction_monitor.py:270-290, 411-413](file:///d:/Daily/Tool/src/distraction_monitor.py#L270-L290).
- **Kịch bản tái hiện:**
  1. `PomodoroApp` giữ bản `self.config` cũ từ lúc khởi động (`main.py:259`). Mỗi 15s, `DistractionMonitor.save_daily_stats()` đọc `config.json`, cập nhật `daily_usage`, ghi ra đĩa; ngay sau đó `persist_checklist_state()` gọi `save_config(self.config)` (`main.py:493`) **ghi đè bản RAM cũ lên đĩa, xóa sạch `daily_usage` mới**. Ngược lại, nếu người dùng đổi cài đặt đúng giữa lúc `save_daily_stats()` đang read-modify-write (`280`→`288`), thay đổi cài đặt bị đè mất.
  2. Khi `os.replace(temp_file, CONFIG_FILE)` vấp `PermissionError` thoáng qua (Windows Defender/OneDrive quét file), `_write_config_unlocked` (`61-65`) fallback sang `open(CONFIG_FILE, 'w')` (truncate 0 byte, không atomic). Nếu app tắt đột ngột lúc này, file bị hỏng; lần mở sau `load_config()` (`45-46`) nuốt mọi `Exception`, trả `DEFAULT_CONFIG.copy()` rồi auto-save sau 15s ghi đè trắng toàn bộ lịch sử.
- **Tác động:** Mất vĩnh viễn toàn bộ `daily_usage`, `daily_history`, `custom_goal_presets` và cấu hình người dùng.
- **Đề xuất xử lý:** Tạo hàm `update_config(mutator)` giữ `_CONFIG_LOCK` cho trọn chu kỳ read-modify-write (và `deepcopy` trước khi `json.dump`); bỏ hoàn toàn fallback `open(CONFIG_FILE, 'w')`, thay bằng retry `os.replace` 3–5 lần + `fsync` + lưu `config.json.bak`; khi JSON corrupt thì sao lưu ra `.corrupt.<ts>` và khôi phục từ `.bak` thay vì âm thầm reset.

#### F-02 [P0] `Cap_Nhat_Focus_Flow.bat` không kiểm tra lỗi & sai script đóng gói `scripts/`/`dist/`
- **Bằng chứng:** [Cap_Nhat_Focus_Flow.bat:15-115](file:///d:/Daily/Tool/Cap_Nhat_Focus_Flow.bat#L15-L115), [scripts/Build_FocusFlow.bat:16, 19-20](file:///d:/Daily/Tool/scripts/Build_FocusFlow.bat#L16-L20), [dist/Focus Flow/Chay_Focus_Flow.bat:6-11](file:///d:/Daily/Tool/dist/Focus%20Flow/Chay_Focus_Flow.bat#L6-L11), [dist/Focus Flow/Tao_Shortcut_Desktop.bat:9-10](file:///d:/Daily/Tool/dist/Focus%20Flow/Tao_Shortcut_Desktop.bat#L9-L10), [scripts/Chay_Pomodoro.bat:8](file:///d:/Daily/Tool/scripts/Chay_Pomodoro.bat#L8), [scripts/Chay_Pomodoro_Khong_Hien_Console.vbs:8](file:///d:/Daily/Tool/scripts/Chay_Pomodoro_Khong_Hien_Console.vbs#L8).
- **Kịch bản tái hiện:**
  1. Chạy `Cap_Nhat_Focus_Flow.bat` khi rớt mạng, URL lỗi hoặc cài ở `Program Files` không có quyền Admin: script chạy `taskkill /f /im "Focus Flow.exe"` (`59`) **trước** khi tải (`70`), không kiểm tra `%ERRORLEVEL%` sau `Invoke-WebRequest` (`70`), `Expand-Archive` (`81`), `xcopy` (`96`), không kiểm tra có `Focus Flow.exe` trong payload, nhưng vẫn in `"CHÚC MỪNG! BẠN ĐÃ CẬP NHẬT ... THÀNH CÔNG!"` (`109`).
  2. `scripts/Build_FocusFlow.bat` chạy `pyinstaller ... main.py` ghi đè `Focus Flow.spec` (`16`), tự copy `dist\Focus Flow\Chay_Focus_Flow.bat` đè lên chính nó (`19-20`), thiếu `Cap_Nhat_Focus_Flow.bat`. Các `.bat` hiện có trong `dist/Focus Flow/` đang trỏ nhầm `..\main.py` và thiếu file `.vbs`.
- **Tác động:** Người dùng cập nhật hỏng giữa chừng nhưng tưởng thành công; chạy shortcut/launcher trong bản `dist` bị lỗi không mở được app.
- **Đề xuất xử lý:** Kiểm tra `%ERRORLEVEL%` và sự tồn tại của `Focus Flow.exe` trong payload trước khi `taskkill` hay `xcopy`; sửa `Build_FocusFlow.bat` build bằng `Focus Flow.spec`, copy đúng `Cap_Nhat_Focus_Flow.bat` và launcher trỏ `Focus Flow.exe`.

#### F-03 [P0] Phá khóa Hardcore Break & xung đột Mini Mode (`F8` / `F9` trong Break hoặc Modal)
- **Bằng chứng:** [main.py:474-488, 781-801, 903-913](file:///d:/Daily/Tool/main.py#L781-L801), [web/index.html:152, 163-176, 2371, 2772, 6865-6870](file:///d:/Daily/Tool/web/index.html#L6865-L6870).
- **Kịch bản tái hiện:**
  1. Đang ở `STATE_BREAK` (khóa nghỉ toàn màn hình), bấm phím `F9` → mở `#leisureTimerModal` (`z-index: 1100` > `#restModalOverlay` `900`), chọn `30 Phút` → gọi `set_custom_timer(30, "movie")` ép `self.state = STATE_IDLE` thoát khóa break nhưng vẫn kẹt cờ `is_fullscreen_overlay = True` và `TopMost`.
  2. Đang ở `STATE_BREAK` (hoặc đang ở 20s `#reflectionModal` / 15s `#eyeCareFinishedModal`), bấm `F8` → bật `is_mini_mode = True` và thêm class `body.mini-mode`. Khi `enter_break_mode()` chạy, Python gọi `toggle_fullscreen()` mà không reset `is_mini_mode = False` hay gỡ class `mini-mode`. Do CSS `body.mini-mode .rest-modal-overlay { display: none !important; }` (`web/index.html:152`), màn hình nghỉ Zen biến mất hoàn toàn và `.mini-hud-widget` (có nút đóng/skip) bị kéo giãn ra toàn màn hình.
- **Tác động:** Vô hiệu hóa cơ chế khóa nghỉ kỷ luật và làm hỏng hoàn toàn màn hình nghỉ ngơi.
- **Đề xuất xử lý:** Chặn `F8`/`F9` trong JS khi `appState === "BREAK"` hoặc có modal active; từ chối `set_custom_timer`/`toggle_mini_mode` ở Python khi `state == STATE_BREAK`; trong `enter_break_mode()` luôn reset `is_mini_mode = False` và gọi `document.body.classList.remove('mini-mode')`.

#### F-04 [P0] `manage_single_instance()` giết mù PID cũ & `on_close()` chạy đúp
- **Bằng chứng:** [main.py:150, 184-201, 1136-1156, 1367-1368](file:///d:/Daily/Tool/main.py#L184-L201).
- **Kịch bản tái hiện:**
  1. Tắt app đột ngột (End Task / mất điện), file `.app.pid` còn sót lại. Sau khi khởi động lại Windows, nếu OS cấp lại số PID đó cho ứng dụng khác (Chrome/VS Code), mở Focus Flow sẽ gọi `os.kill(old_pid, 9)` (`192`) **không kiểm tra tên process**.
  2. Mở app khi đang học dở → instance mới giết tức thì instance cũ mà không gọi `on_close()`, làm mất ca đang chạy + tối đa 15s dữ liệu chưa lưu. Mở 2 cửa sổ sát nhau (`<100ms`) vẫn có thể race TOCTOU.
  3. Bấm nút `X` gọi `Api.close_app()` → `on_close()` → `window.destroy()` kích hoạt lại sự kiện `events.closed` → chạy `on_close()` lần 2.
- **Tác động:** Nguy cơ tắt nhầm phần mềm khác trên máy hoặc mất dữ liệu phiên học.
- **Đề xuất xử lý:** Thay `.app.pid` + `os.kill` bằng Windows Named Mutex (`kernel32.CreateMutexW`); nếu đã có instance thì kích hoạt focus cửa sổ cũ rồi thoát instance mới; thêm cờ `_closing` trong `on_close()`.

---

### 2.3. Chi tiết các lỗi mức P1

#### F-05 [P1] Race / Double-click ở `_on_break_finished()`, `skip_phase()`, `#reflectionModal`, `#eyeCareFinishedModal` & `Space`
- **Bằng chứng:** [main.py:588-589, 685-707, 781-810, 853, 855-895, 1370-1371](file:///d:/Daily/Tool/main.py#L855-L895), [web/index.html:6627, 6674, 6721, 6852, 8528-8555, 8598-8614](file:///d:/Daily/Tool/web/index.html#L8528-L8555).
- **Repro:** (1) Double-click `"Vào ca tiếp theo"` hoặc `Skip` khi đang `STATE_BREAK`: `_on_break_finished` không có `_state_lock` và không kiểm tra `self.state == STATE_BREAK`, làm `self.current_session += 1` (`880`) tăng 2 lần (Ca 1 → Ca 3) và `toggle_fullscreen()` bật/tắt 2 lần lệch pha. (2) Double-click `Skip` ở Focus: click 1 mở `#reflectionModal` (bật `reflTimer` 20s), click 2 thấy `_reflection_pending == True` (`687`) nên vào thẳng `enter_break_mode()`, nhưng `reflTimer` vẫn chạy ngầm và 20s sau gọi `submitSessionReflection()` → `enter_break_mode()` lần 2, đẻ thêm `_watchdog_loop`. (3) Giữ phím `Space` (`6852` thiếu `if (e.repeat) return;`) spam `start_timer`/`toggle_pause`.
- **Tác động:** Nhảy sai số ca, chạy trùng watchdog khóa màn hình, bị giật ngược vào Break sau 20s.
- **Đề xuất xử lý:** Khóa `_state_lock` và guard `state == STATE_BREAK` trong `_on_break_finished()`; trong `enter_break_mode()` luôn đóng `#reflectionModal`/`#eyeCareFinishedModal` và clear `reflTimer`/`eyeCareCountdownTimer`; thêm `e.repeat` guard và disable nút khi đang xử lý.

#### F-06 [P1] `_timer_loop()` thiếu `_state_lock` & `start_timer()` khi `_reflection_pending=True` lặp ca học
- **Bằng chứng:** [main.py:507-592, 633-650, 709-739](file:///d:/Daily/Tool/main.py#L633-L650).
- **Repro:** `_timer_loop` đọc/trừ `remaining_seconds` ngoài `_state_lock`; nếu bấm Reset đúng lúc `remaining_seconds == 1`, loop vẫn có thể trừ về `0` và kích `_on_focus_finished()`. Ngoài ra khi `_reflection_pending=True` (`remaining_seconds == 0`, đã cộng `completed_today += 1`), gọi `start_timer()` xóa `_reflection_pending = False` (`635`) và đặt `state = STATE_FOCUS` với `remaining_seconds == 0`, tick sau kích `_on_focus_finished()` lần 2.
- **Tác động:** Lệch trạng thái khi thao tác sát tích tắc 0s hoặc đếm đúp ca học.
- **Đề xuất xử lý:** Bọc đọc/ghi `state` và `remaining_seconds` trong `_state_lock`; thêm `if self._reflection_pending: return` trong `start_timer()`.

#### F-07 [P1] `apply_preset()`, `set_custom_timer()`, `extend_eyecare_work()` làm lệch phiên, nudge & `DistractionMonitor`
- **Bằng chứng:** [main.py:461-488, 595-608, 724-738, 1320-1336, 1380-1386](file:///d:/Daily/Tool/main.py#L461-L488), [web/index.html:6880-6921, 7208-7210, 7280-7290, 8670-8677](file:///d:/Daily/Tool/web/index.html#L7280-L7290).
- **Repro:** (1) Đang Focus 35/50 phút, đổi preset ở Tab 4 (`apply_preset`) hoặc Titlebar (`set_custom_timer`) hoặc chuyển chế độ sang `Bảo vệ mắt`: đưa thẳng về `STATE_IDLE` không hỏi xác nhận, không reset `session_records` & `session_task_times`, không hủy `reflTimer`/`eyeCareCountdownTimer`, và `set_custom_timer` quên gọi `stop_monitoring()`. (2) `extend_eyecare_work(5)` thiếu `_state_lock`, không clamp `minutes >= 1`, không bật lại `start_monitoring()`, giữ `focus_duration = 3000` làm lệch `_check_productivity_nudges`, và cộng đúp `completed_today` khi hết 5p.
- **Tác động:** Mất ca đang học dở, dữ liệu tracking dồn sai sang ca sau, sai số ca hoàn thành.
- **Đề xuất xử lý:** Giữ `_state_lock`, đồng bộ reset/stop/start `distraction_monitor` & `checklist`, dùng `total_target_seconds` cho nudges, và hỏi xác nhận trên UI nếu đang chạy Focus.

#### F-08 [P1] `DistractionMonitor` race sinh 2 `_worker_loop`, xóa `allowed_hwnds` khi Resume & thiếu `_data_lock`
- **Bằng chứng:** [src/distraction_monitor.py:177-190, 229-233, 408-414, 441, 479-480, 553-555](file:///d:/Daily/Tool/src/distraction_monitor.py#L177-L190).
- **Repro:** Pause rồi Resume nhanh trong `<1s`: `stop_monitoring()` chỉ đặt `is_monitoring = False`, `start_monitoring()` đặt lại `True` và spawn thread mới nên thread cũ thức dậy sau `sleep(1)` vẫn thấy `is_monitoring == True` → 2 `_worker_loop` chạy song song, cộng x2 thời gian. Ngoài ra `start_monitoring()` gọi `allowed_hwnds.clear()` (`184`) làm mất quyền cho phép tạm khi Resume, và `snooze_hwnd()` (`232`) sửa `snoozed_hwnds` không khóa `_data_lock`.
- **Tác động:** Thống kê chạy nhanh gấp đôi thực tế; bật lại cảnh báo dù đã cho phép trong phiên; nguy cơ `RuntimeError` khi duyệt dict/set đa luồng.
- **Đề xuất xử lý:** Gắn mỗi worker một `threading.Event` riêng (`stop_event`), chỉ xóa `allowed_hwnds` trong `_reset_session_unlocked()`, khóa `_data_lock` cho `snoozed_hwnds`, `custom_study_keywords`, `allowed_video_titles`.

#### F-09 [P1] Trôi timer tích lũy & Sleep/Hibernate đóng băng đồng hồ nhưng tính nhầm thời gian ngủ máy vào AFK
- **Bằng chứng:** [main.py:63-74, 507-592, 1113-1122](file:///d:/Daily/Tool/main.py#L507-L592).
- **Repro:** `_timer_loop` dùng `time.sleep(1.0)` + `remaining_seconds -= 1`: trễ I/O mỗi vòng làm trôi ~60–150s mỗi ca 50p. Khi Windows Sleep 15 phút rồi mở lại, vòng lặp bị OS đóng băng nên đồng hồ không trừ giây nào (Break vẫn kẹt nguyên 10p), nhưng `GetTickCount()` (`69`) vẫn đếm qua Sleep nên `get_windows_idle_seconds()` trả về `~900s >= 600s`, kích hoạt AFK pause và cho phép user trừ oan 15 phút học thật trước khi ngủ máy.
- **Tác động:** Đồng hồ chậm hơn thực tế; kẹt màn hình Break sau Sleep; trừ nhầm thời gian học thật.
- **Đề xuất xử lý:** Tính tiến độ theo `time.monotonic()` (hoặc wall/RTC cho Break qua Sleep) và thay `GetTickCount()` bằng `QueryUnbiasedInterruptTime`.

#### F-10 [P1] Thiếu `ctypes` `argtypes`/`restype` & `.ToInt32()` cắt 64-bit HANDLE, leak `HDESK`/`HANDLE` mỗi giây
- **Bằng chứng:** [main.py:80-82, 339, 621, 829, 939, 1284, 1400, 1413](file:///d:/Daily/Tool/main.py#L80-L82), [src/distraction_monitor.py:53, 84-92](file:///d:/Daily/Tool/src/distraction_monitor.py#L84-L92).
- **Repro:** `OpenInputDesktop`/`CloseDesktop` (gọi mỗi 1s ở `is_windows_desktop_locked`) và `OpenProcess`/`QueryFullProcessImageNameW`/`CloseHandle` (gọi mỗi 1s ở `get_active_window_info`) không khai báo `argtypes`/`restype`, mặc định là `c_int` 32-bit. Handle 64-bit bị cắt ngắn khiến `CloseDesktop`/`CloseHandle` thất bại và rò rỉ handle mỗi giây. Các chỗ gọi `Handle.ToInt32()` có thể lỗi `OverflowException` trên 64-bit.
- **Tác động:** Rò rỉ kernel handle liên tục trong suốt phiên làm việc; lỗi nhận diện process ở một số cửa sổ.
- **Đề xuất xử lý:** Khai báo đầy đủ `argtypes`/`restype` (`wintypes.HANDLE`, `wintypes.HWND`, `wintypes.BOOL`, `wintypes.DWORD`) và đổi `.ToInt32()` → `.ToInt64()`.

#### F-11 [P1] Sai đường dẫn `_internal/sounds` khi đóng gói PyInstaller 6 & crash `PermissionError` ở thư mục chỉ đọc
- **Bằng chứng:** [src/sound_manager.py:7-28](file:///d:/Daily/Tool/src/sound_manager.py#L7-L28), [src/config_manager.py:8-13, 66](file:///d:/Daily/Tool/src/config_manager.py#L8-L13), [main.py:150, 256](file:///d:/Daily/Tool/main.py#L150), [Focus Flow.spec:46-54](file:///d:/Daily/Tool/Focus%20Flow.spec#L46-L54).
- **Repro:** (1) Trong bản build PyInstaller 6 `--onedir`, `sound_manager.py` đặt trong `_internal/`, nên `dirname(dirname(__file__))` trỏ ra thư mục cha ngoài `_internal` thay vì `_internal/sounds`. (2) Nếu giải nén hoặc cài app vào `C:\Program Files\Focus Flow` và chạy bằng Standard User: `ensure_sounds()` thiếu `try/except` gây **crash `PermissionError` lúc khởi động** nếu thiếu wav; còn `config.json` & `.app.pid` ghi vào thư mục cài đặt thất bại âm thầm.
- **Tác động:** App mất file âm thanh đóng gói, hoặc crash / mất toàn bộ cài đặt & lịch sử khi không có quyền Admin.
- **Đề xuất xử lý:** Đọc tài nguyên (`web`, `sounds`, `assets`) qua `sys._MEIPASS`, chuyển toàn bộ file ghi (`config.json`, lock, logs) sang `%LOCALAPPDATA%\FocusFlow\`, và bọc `try/except` cho `ensure_sounds()`.

#### F-12 [P1] Lỗi In-App Auto-Updater (`_run_in_app_update`): `BadZipFile`, kẹt modal do escape `\`, bỏ qua lưu stats & flags Win32 sai
- **Bằng chứng:** [main.py:127-131, 977-1111](file:///d:/Daily/Tool/main.py#L977-L1111), [web/index.html:12788-12892, 12901-12933](file:///d:/Daily/Tool/web/index.html#L12788-L12892).
- **Repro:** (1) `check_github_update` fallback `download_url = html_url` (`127`) nếu release chưa gắn `.zip` → tải HTML rồi nổ `BadZipFile`. (2) Thiếu kiểm tra `Focus Flow.exe` trong gói giải nén (`1036-1040`). (3) Kết hợp `CREATE_NO_WINDOW | DETACHED_PROCESS` (`1088-1091`, Microsoft cấm dùng chung). (4) Gọi `os._exit(0)` (`1106`) mà không gọi `save_daily_stats()`/`persist_checklist_state()`. (5) Khi lỗi và `str(e)` chứa `\` (vd đường dẫn `C:\...`) hoặc `\r`, dòng `1110` không escape `\` → `SyntaxError` trong JS khiến `onUpdateError` không chạy, `isUpdatingInProgress` kẹt `true` và nút đóng đã bị ẩn (`12829`). (6) Batch sinh ra không đợi `msedgewebview2.exe`, bỏ qua lỗi `xcopy` & vỡ nếu path chứa dấu `'`. (7) `manualCheckUpdate` (`12901`) không disable nút & ghi đè `latestUpdateInfo` khi lỗi mạng.
- **Tác động:** Kẹt cứng modal loading phải tắt app; mất 15s dữ liệu cuối; cập nhật lỗi âm thầm ở `Program Files`.
- **Đề xuất xử lý:** Yêu cầu asset `.zip` hợp lệ và có `Focus Flow.exe`; lưu stats trước `os._exit`; dùng `json.dumps(str(e))` ở `main.py:1110`; bỏ `DETACHED_PROCESS`; truyền path qua env var và kiểm tra `%ERRORLEVEL%` copy.

#### F-13 [P1] Qua nửa đêm `00:00` xóa sạch tracking ca đang học
- **Bằng chứng:** [main.py:515-528](file:///d:/Daily/Tool/main.py#L515-L528), [src/distraction_monitor.py:149-162](file:///d:/Daily/Tool/src/distraction_monitor.py#L149-L162).
- **Repro:** Bắt đầu ca 50 phút lúc 23:30; lúc 00:00 `on_date_changed` gọi `_reset_session_unlocked()` (`159`), xóa trắng `session_records`, `session_events`, `session_total_seconds`.
- **Tác động:** Mất sạch dữ liệu theo dõi của phần ca học trước nửa đêm trong Báo cáo độ tinh khiết.
- **Đề xuất xử lý:** `on_date_changed` chỉ reset bộ đếm theo ngày (`usage_records`, `total_tracked_seconds`), giữ nguyên `session_*` nếu ca đang chạy (`STATE_FOCUS`/`PAUSED`).

#### F-14 [P1] `Alt+F4` thoát app tức thì trong `STATE_BREAK`
- **Bằng chứng:** [main.py:318-322, 1136-1156, 1456-1472](file:///d:/Daily/Tool/main.py#L1136-L1156).
- **Repro:** Đang khóa nghỉ Hardcore Break (`STATE_BREAK`), nhấn `Alt+F4`. Pywebview không gắn `window.events.closing`, nên app thoát ngay tức thì (tương tự khi bấm `Alt+F4` giữa ca Focus cũng không lưu trạng thái ca dở).
- **Tác động:** Lách khóa nghỉ dễ dàng chỉ bằng `Alt+F4`.
- **Đề xuất xử lý:** Đăng ký `window.events.closing` chặn đóng khi đang ở Hardcore Break và lưu snapshot ca dở nếu thoát lúc Focus.

#### F-15 [P1] XSS / HTML attribute injection qua `escapeUpdateHtml()` thiếu quote `"`/`'`
- **Bằng chứng:** [web/index.html:7790, 7855, 12686-12689](file:///d:/Daily/Tool/web/index.html#L12686-L12689).
- **Repro:** Mở tab/cửa sổ web hoặc tạo mục tiêu checklist có tiêu đề chứa `" onmouseover="alert(1)`. `escapeUpdateHtml` chỉ replace `& < >` nên khi nhúng vào `title="${safeTitle}"` (`7790`) và `title="${safeText}"` (`7855`), chuỗi thoát khỏi thuộc tính HTML và thực thi JS trong WebView2 (nơi có bridge `window.pywebview.api`).
- **Tác động:** Rủi ro thực thi mã JS trái phép từ tiêu đề cửa sổ/web bên ngoài.
- **Đề xuất xử lý:** Escape thêm `"` → `&quot;` và `'` → `&#39;` trong `escapeUpdateHtml()` (hoặc gán `el.title = ...` qua DOM API).

#### F-16 [P1] Thứ tự `z-index` sai: Toast bị Modal che, Theme Popover & Modal cũ đè lên Break/Friction
- **Bằng chứng:** [web/index.html:2341, 2371, 2772, 3082, 3113, 4453](file:///d:/Daily/Tool/web/index.html#L2341).
- **Repro:** `.toast-container` (`1000`) thấp hơn `.modal-backdrop` (`1100`) nên thông báo lỗi trong `#goalPresetsModal`/`#updateModalBackdrop` bị che khuất. `#themePopover` (`1050`) cao hơn `.friction-modal` (`990`), `.reflection-modal` (`950`), `.rest-modal-overlay` (`900`) và không tự đóng khi chuyển pha; `#customTimerModal`/`#leisureTimerModal` (`1100`) cũng đè lên màn hình nghỉ nếu đang mở lúc hết giờ.
- **Tác động:** Người dùng không thấy toast thông báo; popover/modal cũ che mất nút điều khiển màn hình nghỉ.
- **Đề xuất xử lý:** Chuẩn hóa thang `z-index`: `popover (800) < modal-backdrop (1000) < reflection/friction (1100) < rest-modal (1200) < toast (1300)` và chủ động đóng mọi modal/popover phụ khi mở Reflection/Break/Friction.

#### F-17 [P1] Overlay toàn màn hình & Theme Popover thiếu `overflow-y: auto` gây mất nút ở DPI 125%–150%
- **Bằng chứng:** [web/index.html:100, 2766-2783, 3077-3092, 3108-3124, 4440-4463](file:///d:/Daily/Tool/web/index.html#L2766-L2783).
- **Repro:** Trên laptop 1366×768 bật DPI 150% (viewport cao ~512px) hoặc kéo thấp cửa sổ `< 560px`, mở `#themePopover`, `#eyeCareFinishedModal`, hoặc `#restModalOverlay`. Vì dùng `position: fixed; inset: 0; justify-content: center` và `body { overflow: hidden }` không có `overflow-y: auto`, các nút phía dưới bị cắt ngoài màn hình và không thể cuộn tới.
- **Tác động:** Không bấm được `Mở khóa khẩn cấp`, `Nghỉ mắt ngay` hay 2 card theme cuối.
- **Đề xuất xử lý:** Thêm `overflow-y: auto` + `margin: auto 0` cho container con của overlay; thêm `max-height: calc(100vh - 56px); overflow-y: auto` cho `#themePopover`.

#### F-18 [P1] Tràn layout ngang ở `#tab-study` (520px) & `min_size=(240, 75)` cho cửa sổ Full
- **Bằng chứng:** [main.py:1460-1463](file:///d:/Daily/Tool/main.py#L1460-L1463), [web/index.html:765-793, 1182-1281, 1308-1343, 1473-1485, 6931](file:///d:/Daily/Tool/web/index.html#L765-L793).
- **Repro:** Ngay ở chiều rộng mặc định `520px`, bấm `#btnToggleYtbStudy` đổi nhãn thành `"✓ Đang cho phép YouTube/FB học bài"` (`white-space: nowrap`) khiến hàng `.duration-quick-row` (6 pills + nút YouTube/FB, không `flex-wrap`) tràn khỏi 484px nội dung. Kéo nhỏ cửa sổ xuống dưới 470px (được phép tới `240x75`) cắt mất nút đóng `.tb-btn` và thanh tab.
- **Tác động:** Vỡ/cắt nút thao tác ngay ở kích thước chuẩn hoặc khi resize.
- **Đề xuất xử lý:** Thêm `flex-wrap: wrap` cho `.duration-quick-row`, rút ngắn label active thành `"✓ YouTube/FB: Học"`, đặt `min_size=(480, 560)` ở chế độ Full và chỉ hạ `min_size` khi bật Mini Mode.

#### F-19 [P1] Lệch đồng bộ JS↔Python: Movie/Leisure rơi vào Study Reflection, Audio unmute chết, lệch Duration Pills & YouTube Whitelist
- **Bằng chứng:** [main.py:477, 724-738, 776-779, 1269-1271, 1320-1327](file:///d:/Daily/Tool/main.py#L776-L779), [web/index.html:5704, 6736, 6892-6943, 7208-7215, 7264-7309, 8670-8677, 8961, 10679](file:///d:/Daily/Tool/web/index.html#L10679).
- **Repro:**
  1. Bấm `F9` chọn `"Giải lao tự do"` (`app_mode = "movie"`): khi hết giờ, `main.py:776-779` chỉ kiểm tra `eyecare` rồi rơi vào `else`, bật `showReflectionModal` ("Đánh giá ca học"), cộng thành ca học trong thống kê và ép khóa nghỉ (`showMovieFinishedModal` ở `7302` không bao giờ chạy).
  2. Bấm bỏ tắt tiếng nhạc nền (`toggleAmbientMute()` ở `10679`) khi đang học: hàm check `window.lastStatus` (`undefined`) nên không phát lại nhạc.
  3. Tab 1 (`50'` hardcode `active`) và Tab 4 preset pills không đồng bộ; `quickSetTimer` ở EyeCare (`7210`) gọi `apply_preset` ghi đè preset Study trong `config.json`.
  4. Cho phép cả ca YouTube trên `#frictionModal` (`6736`) không sync `#btnToggleYtbStudy`.
- **Đề xuất xử lý:** Tách nhánh `app_mode == "movie"` trong `_on_focus_finished`; thay `window.lastStatus` bằng `appState === "FOCUS"`; viết hàm `syncDurationPillsUI()` dùng chung và tách preset EyeCare khỏi Study.

#### F-20 [P1] Nút 1-click `"Vào ca tiếp theo"` vô hiệu hóa nút `"Mở khóa khẩn cấp (Giữ 3s)"`
- **Bằng chứng:** [web/index.html:6622-6643, 8420-8446](file:///d:/Daily/Tool/web/index.html#L6622-L6643), [main.py:1370-1371](file:///d:/Daily/Tool/main.py#L1370-L1371).
- **Repro:** Trên màn hình nghỉ `#restModalOverlay`, ngay phía trên nút yêu cầu giữ 3 giây `"Mở khóa khẩn cấp (Giữ 3s)"` là nút `"Vào ca tiếp theo"` (`earlyFinishBreak()`) cho thoát chỉ bằng 1 click — cả 2 cùng gọi `Api.start_next_session_early()`.
- **Đề xuất xử lý:** Ở chế độ Hardcore, ẩn nút 1-click `#restActionsRow`; ở chế độ Soft, bỏ nút giữ 3s thừa.

#### F-21 [P1] Nghỉ Fullscreen chỉ che 1 màn hình, bỏ trống màn hình phụ
- **Bằng chứng:** [main.py:789-801, 838-843](file:///d:/Daily/Tool/main.py#L789-L843).
- **Repro:** Dùng 2 màn hình; khi vào `STATE_BREAK`, `toggle_fullscreen()` chỉ phủ màn hình chứa app. Màn hình phụ vẫn sáng bình thường và nếu click sang màn hình phụ, `_watchdog_loop` giật focus về màn hình 1 mỗi 1s gây nhấp nháy.
- **Đề xuất xử lý:** Tạo thêm cửa sổ che đen trên các màn hình còn lại qua `EnumDisplayMonitors` / `Screen.AllScreens`.

---

### 2.4. Chi tiết các lỗi mức P2 & P3

- **F-22 [P2] `Api.submit_reflection()` vứt bỏ rating & nội dung ghi chú** ([main.py:1373-1374](file:///d:/Daily/Tool/main.py#L1373-L1374), [web/index.html:6648-6677, 8548-8555](file:///d:/Daily/Tool/web/index.html#L8548-L8555)): Bấm Lưu đúc kết cuối ca không lưu đi đâu vì `trap_notebook.py` không được import. *Xử lý:* Bỏ modal nhập thừa hoặc lưu vào lịch sử ca.
- **F-23 [P2] Config `auto_loop` chết & `toggle_pause`/`reset_timer` quên dọn flag phụ** ([src/config_manager.py:23](file:///d:/Daily/Tool/src/config_manager.py#L23), [main.py:589, 662-683, 885](file:///d:/Daily/Tool/main.py#L885), [web/index.html:8761-8767](file:///d:/Daily/Tool/web/index.html#L8761-L8767)): `main.py:885` đọc `auto_start_next_focus` thay vì `auto_loop` và truyền `auto_start=False`; `toggle_pause` không reset `window.idlePausedFlag`; `reset_timer` quên reset `_locked_streak_sec = 0`. *Xử lý:* Thống nhất key `auto_loop` và dùng `_clear_idle_state()`.
- **F-24 [P2] `_worker_loop` drift + dùng `time.time()` nhạy cảm lùi giờ + `adjust_idle_seconds` trừ dồn 1 key** ([src/distraction_monitor.py:408-414, 537, 552, 838-851](file:///d:/Daily/Tool/src/distraction_monitor.py#L408-L414), [main.py:555, 574, 815](file:///d:/Daily/Tool/main.py#L555)): Chỉnh lùi giờ Windows làm treo cooldown 8s/120s & auto-save 15s; `adjust_idle_seconds` trừ toàn bộ giây AFK vào duy nhất key lớn nhất thay vì phân bổ theo khoảng thời gian. *Xử lý:* Chuyển interval/cooldown sang `time.monotonic()`.
- **F-25 [P2] ~60 khối `except Exception: pass` nuốt lỗi im lặng & thiếu logging** ([main.py](file:///d:/Daily/Tool/main.py), [src/*.py](file:///d:/Daily/Tool/src/config_manager.py), [Focus Flow.spec:38](file:///d:/Daily/Tool/Focus%20Flow.spec#L38)): Bản `--noconsole` không ghi log ra file nên không thể debug khi phát sinh lỗi môi trường. *Xử lý:* Thêm `RotatingFileHandler` vào `%LOCALAPPDATA%\FocusFlow\logs\app.log`.
- **F-26 [P2] `HWND_BROADCAST` khi tắt màn hình, `waveOutSetVolume(0)` lệch thiết bị & `sound_enabled` chết** ([src/system_actions.py:19, 23](file:///d:/Daily/Tool/src/system_actions.py#L19), [src/sound_manager.py:55-89](file:///d:/Daily/Tool/src/sound_manager.py#L55-L89), [src/config_manager.py:19](file:///d:/Daily/Tool/src/config_manager.py#L19)): Nên gửi `SC_MONITORPOWER` tới HWND của Focus Flow, bỏ `PlaySound`/`MessageBeep` khi `sound_volume == 0`, và nối `sound_enabled` vào UI.
- **F-27 [P2] Keyword học tập 1 ký tự vô hiệu hóa bộ lọc & chuỗi dài tràn BrainDump (thiếu Lock)** ([src/distraction_monitor.py:438-443](file:///d:/Daily/Tool/src/distraction_monitor.py#L438-L443), [src/productivity_toolkit.py:247-298](file:///d:/Daily/Tool/src/productivity_toolkit.py#L247-L298), [web/index.html:2156-2162](file:///d:/Daily/Tool/web/index.html#L2156-L2162)): Lọc bỏ keyword `< 2` ký tự; thêm `min-width: 0; overflow-wrap: anywhere;` cho `.parking-text` và `RLock` cho `BrainDumpManager`.
- **F-28 [P2] Thiếu `min-height: 0` trên Flex container & ép `520x720` tràn DPI cao / mất cửa sổ khi rút màn hình phụ** ([main.py:869, 950](file:///d:/Daily/Tool/main.py#L869), [web/index.html:261, 1378-1405, 1785-2231](file:///d:/Daily/Tool/web/index.html#L1378-L1405)): Thêm `min-height: 0` cho `.main-workspace` & `.tab-view.active`; kẹp kích thước khôi phục theo work area của màn hình hiện tại và đưa về màn hình chính nếu tọa độ nằm ngoài vùng hiển thị.
- **F-29 [P2] Tab 3 Analytics chớp sai dữ liệu hôm nay, thiếu Loading/Error state & Copy sai phạm vi** ([web/index.html:7430-7466, 7628-7680, 7755-7768, 8905](file:///d:/Daily/Tool/web/index.html#L7628-L7680)): Hiển thị Loading khi tải ngày cũ, gắn `.catch()` báo lỗi, thêm empty state cho biểu đồ 7 ngày và đồng bộ `copyPuritySummary()` với `analyticsScope`.
- **F-30 [P2] Xóa hết 1-click không xác nhận, lệch `idx`, toast sai ở `addBreakMinutes`, `currentTab` chưa khai báo, hồi quy `setTargetSessions` & fallback `'v2.0.0'`** ([web/index.html:5823, 5893, 7094, 8349, 8438-8442, 8679-8691, 12775](file:///d:/Daily/Tool/web/index.html#L8349), [main.py:1388-1395](file:///d:/Daily/Tool/main.py#L1388-L1395)): Thêm xác nhận cho nút `"Xóa hết"`, dùng ID duy nhất thay index, kiểm tra `res === "ok"` trong `addBreakMinutes`, khai báo `currentTab`, khôi phục hoặc dọn `setTargetSessions()`, đồng bộ version fallback.
- **F-31 [P2] Độ tương phản thấp & làm mờ quá mức khi đếm giờ** ([web/index.html:58, 1618, 3143, 4708-4722](file:///d:/Daily/Tool/web/index.html#L58)): `--text-dim` (`#475569` / `#5c5369`) đạt ~2.3:1–2.7:1 (dưới chuẩn WCAG AA 4.5:1) và `body.timer-running` giảm `opacity: 0.35` toàn bộ checklist. Nên nâng `--text-dim` lên `#94a3b8` (`#a89bb8` cho Lofi) và nâng `opacity` checklist lúc chạy lên `0.75`.
- **F-32 [P3] Code chết & module Tkinter thừa** ([src/focus_spotlight.py](file:///d:/Daily/Tool/src/focus_spotlight.py), [src/rest_overlay.py](file:///d:/Daily/Tool/src/rest_overlay.py), [src/purity_report.py](file:///d:/Daily/Tool/src/purity_report.py), [src/trap_notebook.py](file:///d:/Daily/Tool/src/trap_notebook.py), [web/index.html:6201-6255, 7335-7411](file:///d:/Daily/Tool/web/index.html#L6201-L6255)): Nên dọn bỏ các module Tkinter và modal web cũ không còn dùng để nhẹ bộ cài và tránh bảo trì nhầm.
- **F-33 [P3] Lỗi nhỏ lẻ**: `HICON` leak 1 lần lúc startup ([main.py:168-181](file:///d:/Daily/Tool/main.py#L168-L181)); `DEFAULT_CONFIG.copy()` shallow & crash nếu `daily_history: null` ([src/config_manager.py:38-46](file:///d:/Daily/Tool/src/config_manager.py#L38-L46), [main.py:277-278](file:///d:/Daily/Tool/main.py#L277-L278)); `stroke-dasharray: 480` lệch nhẹ so với `2*π*76 ≈ 477.52` ([web/index.html:1574, 8154](file:///d:/Daily/Tool/web/index.html#L1574)); `showIdleReturnModal` hiển thị `"1 phút"` cho 15s ([web/index.html:8772](file:///d:/Daily/Tool/web/index.html#L8772)); `LofiAudioEngine.init` thiếu `.catch()` cho `ctx.resume()` ([web/index.html:9028](file:///d:/Daily/Tool/web/index.html#L9028)).

---

## Phần 3: Đánh giá & tái cấu trúc tính năng (Feature Fit Matrix)

### 3.1. Phân tích chồng chéo bộ 3 ghi chú (MicroChecklist vs BrainDump vs Trap Notebook)
1. **MicroChecklist ([src/productivity_toolkit.py:19-245](file:///d:/Daily/Tool/src/productivity_toolkit.py#L19-L245), [web/index.html:5811-5843](file:///d:/Daily/Tool/web/index.html#L5811-L5843)) — Xương sống thực sự:** Nằm ngay dưới đồng hồ Tab 1, hỗ trợ chọn "Trọng tâm", đếm thời gian `spent_seconds` từng đầu việc theo thời gian thực và đồng bộ sang Tab Thống kê.
2. **BrainDump / Sổ Ý Tưởng ([src/productivity_toolkit.py:247-298](file:///d:/Daily/Tool/src/productivity_toolkit.py#L247-L298), [web/index.html:5882-5904, 6858-6864](file:///d:/Daily/Tool/web/index.html#L5882-L5904)) — Đúng mục tiêu GTD nhưng đang lỡ cỡ:** Phím tắt `Ctrl+Shift+D` chỉ bắt sự kiện trong WebView (không phải global hotkey Windows), nên khi đang làm việc ở app khác không ghi nhanh được. UI vẫn còn sót badge `Bị chặn` (`7556-7557`) và toast cũ `"Sổ Xao Nhãng"` (`7501`), đồng thời thiếu nút đẩy 1 ý tưởng sang MicroChecklist.
3. **Trap Notebook / Reflection Modal ([src/trap_notebook.py:23-259](file:///d:/Daily/Tool/src/trap_notebook.py#L23-L259), [main.py:1373-1374](file:///d:/Daily/Tool/main.py#L1373-L1374), [web/index.html:6648-6677](file:///d:/Daily/Tool/web/index.html#L6648-L6677)) — Thừa và đang "đứt dây":** `Api.submit_reflection` vứt bỏ toàn bộ nội dung người dùng nhập, `trap_notebook.py` không được import. Ép hiện popup 20s cuối mỗi ca sau 50p làm việc vừa trùng vai trò với BrainDump vừa làm chậm nhịp chuyển sang nghỉ.

### 3.2. Các mặc định & luồng thao tác gây khó chịu / phản tác dụng
- **Tự giật cửa sổ to & cướp tiêu điểm:** `_on_distraction_barrier` ([main.py:610-632](file:///d:/Daily/Tool/main.py#L610-L632)) tự bung cửa sổ to + `SetForegroundWindow` khi gặp từ khóa nhạy cảm trong `ENTERTAINMENT_KEYWORDS` (`"game"`, `"shorts"`, `"comic"` được check trước browser/app ở [src/distraction_monitor.py:456-472](file:///d:/Daily/Tool/src/distraction_monitor.py#L456-L472)), dễ bắt nhầm tài liệu kỹ thuật/GitHub; nút snooze 2 phút quá ngắn.
- **Ép 100% Hardcore Break bất chấp config:** `enter_break_mode()` ([main.py:781-853](file:///d:/Daily/Tool/main.py#L781-L853)) luôn bật fullscreen + `TopMost` + watchdog 1s bất kể `hardcore_mode`, thậm chí chạy chồng cả khi chọn `lock` hoặc `screen_off` (tắt màn hình lặp lại mỗi 15s).
- **Rối khái niệm 3 chế độ (Study / Eye Care / Movie-Leisure):** Nút `"Giải lao tự do (F9)"` dùng chung `app_mode = "movie"`, khi hết giờ rơi vào nhánh Study Reflection và cộng thành ca học (`main.py:776-779`). Ngoài ra `Eye Care` ghi đè preset của `Study` trong `config.json`.

### 3.3. Bảng Feature Fit Matrix

| # | Tính năng | Khuyến nghị | Bằng chứng chính (`file:line`) | Lý do thực tế & hướng điều chỉnh |
| :---: | :--- | :---: | :--- | :--- |
| 1 | **Pomodoro** (Study / Eye Care / Leisure / Nudges / Idle / Mini HUD) | **[Tinh gọn]** | [main.py:461-489, 530-608, 776-779, 885](file:///d:/Daily/Tool/main.py#L461-L489); [web/index.html:5676-5783, 6305-6349](file:///d:/Daily/Tool/web/index.html#L5676-L5783) | Cốt lõi 50/10, Mini HUD, AFK detection & 20-20-20 rất tốt. Cần tách rạch ròi `movie`/Giải lao khỏi Reflection/thống kê học, sửa `auto_loop` và tách preset EyeCare khỏi Study. |
| 2 | **Distraction Monitor** (Friction Barrier + Keyword Whitelist) | **[Đổi mặc định]** | [main.py:610-632, 1407-1418](file:///d:/Daily/Tool/main.py#L610-L632); [src/distraction_monitor.py:30-35, 456-486](file:///d:/Daily/Tool/src/distraction_monitor.py#L30-L35) | Rất hữu ích để chặn lướt web vô thức, nhưng mặc định cướp focus ngay lập tức & bắt substring thô quá gắt. Nên nâng grace period 5–10s, cho tắt tự giật cửa sổ và thêm snooze 5–10p. |
| 3 | **Focus Spotlight** | **[Gộp hoặc Bỏ]** | [src/focus_spotlight.py:16-278](file:///d:/Daily/Tool/src/focus_spotlight.py#L16-L278); [main.py:896-901, 1354](file:///d:/Daily/Tool/main.py#L896-L901) | Hoàn toàn mồ côi trên UI, `F9` đã gán cho chức năng khác, lỗi DPI/đa màn hình. Nên bỏ hẳn để tinh gọn codebase. |
| 4 | **Rest Overlay** | **[Đổi mặc định]** | [main.py:781-853](file:///d:/Daily/Tool/main.py#L781-L853); [web/index.html:6571-6645, 8374-8446](file:///d:/Daily/Tool/web/index.html#L6571-L6645); [src/rest_overlay.py](file:///d:/Daily/Tool/src/rest_overlay.py) | Giao diện Zen đẹp, nhưng ép 100% Hardcore Watchdog mặc định gây ức chế khi đang họp/gõ dở. Mặc định nên dùng Soft Break (cho thu nhỏ/thoát), Hardcore là tùy chọn bật thêm. |
| 5 | **MicroChecklist** | **[Giữ nguyên]** | [src/productivity_toolkit.py:19-245](file:///d:/Daily/Tool/src/productivity_toolkit.py#L19-L245); [web/index.html:5811-5843, 6441-6460](file:///d:/Daily/Tool/web/index.html#L5811-L5843) | Thiết kế thực chiến nhất: nhập nhanh bằng Enter, chọn Trọng tâm, tự cộng `spent_seconds`, có Mẫu cá nhân. |
| 6 | **BrainDump** (Sổ Ý Tưởng) | **[Tinh gọn]** | [src/productivity_toolkit.py:247-298](file:///d:/Daily/Tool/src/productivity_toolkit.py#L247-L298); [web/index.html:5882-5904, 7556](file:///d:/Daily/Tool/web/index.html#L5882-L5904) | Bỏ badge `Bị chặn` & toast `"Sổ Xao Nhãng"` thừa, thêm nút chuyển 1-click sang MicroChecklist, và hỗ trợ global hotkey để ghi khi đang dùng app khác. |
| 7 | **Trap Notebook** (Sổ bắt bẫy & Reflection Modal) | **[Gộp hoặc Bỏ]** | [src/trap_notebook.py:23-259](file:///d:/Daily/Tool/src/trap_notebook.py#L23-L259); [main.py:1373-1374](file:///d:/Daily/Tool/main.py#L1373-L1374); [web/index.html:6648-6677](file:///d:/Daily/Tool/web/index.html#L6648-L6677) | Hiện là tính năng "giả" không lưu dữ liệu và chặn đường chuyển sang giờ nghỉ. Nên bỏ `trap_notebook.py` và popup 20s bắt buộc; ghi chú ngắn có thể gộp vào Tab Thống kê nếu cần. |
| 8 | **Purity Report** (Tab 3 Thống kê Web/App) | **[Tinh gọn]** | [web/index.html:5907-6013, 6201-6255](file:///d:/Daily/Tool/web/index.html#L5907-L6013); [src/distraction_monitor.py:488-493](file:///d:/Daily/Tool/src/distraction_monitor.py#L488-L493); [src/purity_report.py](file:///d:/Daily/Tool/src/purity_report.py) | Xem theo Ca / Ngày / 7 ngày & phân bổ theo Mục tiêu rất giá trị. Nên dọn `#purityReportModal` & `purity_report.py` thừa, và tách nhỏ `browser_general` theo domain/tiêu đề chính. |
| 9 | **Sound** (Chuông WAV & Nhạc nền Lofi) | **[Tinh gọn]** | [src/sound_manager.py:55-89](file:///d:/Daily/Tool/src/sound_manager.py#L55-L89); [web/index.html:5785-5807, 9006-9179, 10679](file:///d:/Daily/Tool/web/index.html#L5785-L5807) | Nhạc nền offline + chuông chuyển pha rất hợp. Cần lưu âm lượng Lofi vào config, sửa `window.lastStatus` & `window.currentTheme`, đồng bộ nút tắt tiếng chung (`sound_enabled`). |
| 10 | **System Actions** (Tắt màn hình / Khóa máy) | **[Tinh gọn]** | [src/system_actions.py:12-49](file:///d:/Daily/Tool/src/system_actions.py#L12-L49); [main.py:803-807, 847-851](file:///d:/Daily/Tool/main.py#L803-L807) | Tách bạch với Rest Overlay: nếu chọn `lock` thì không chồng thêm rèm đen sau khi mở khóa; nếu chọn `screen_off` thì không spam tắt lại mỗi 15s khi user chủ động chạm chuột. |
| 11 | **Auto-update** | **[Giữ nguyên]** | [main.py:100-148, 970-1112](file:///d:/Daily/Tool/main.py#L100-L148); [web/index.html:12681-12933](file:///d:/Daily/Tool/web/index.html#L12681-L12933) | Cơ chế kiểm tra nhẹ và tải bản mới trong app rất thực tế (cần vá các lỗi độ tin cậy ở `F-02`, `F-12`). |
| 12 | **System Tray + Khởi động cùng Windows** | **[Bổ sung]** | [main.py:1136-1156](file:///d:/Daily/Tool/main.py#L1136-L1156) | Bấm `X` hiện thoát hẳn app. Thu gọn về khay hệ thống là mảnh ghép thiết yếu cho app chạy hằng ngày (đặc biệt chế độ Bảo vệ mắt). |
| 13 | **Global Hotkeys + Cảnh báo trước giờ nghỉ** | **[Bổ sung]** | [web/index.html:6844-6872](file:///d:/Daily/Tool/web/index.html#L6844-L6872); [main.py:743-780](file:///d:/Daily/Tool/main.py#L743-L780) | Cần global hotkey Windows (`Mini HUD`, `BrainDump`, `Play/Pause`) và thông báo nhỏ góc màn hình trước 30–60s kèm nút `+5p` thay vì đột ngột giật cửa sổ to lên giữa màn hình. |

---

## Phần 4: Đề xuất lộ trình xử lý theo từng đợt

### Đợt 1 — Quick Wins (Làm ngay, ít rủi ro, tác động lớn)
1. **Chặn đường lách Break & lỗi hiển thị tức thì (`F-03`, `F-14`, `F-16`, `F-17`, `F-18`):**
   - Khóa `F8`/`F9` & `Alt+F4` (`events.closing`) trong `STATE_BREAK`, reset `is_mini_mode` khi vào Break.
   - Sửa thứ tự `z-index`, thêm `overflow-y: auto` cho các modal/popover DPI cao, bật `flex-wrap` cho `.duration-quick-row`.
2. **Sửa lỗi đồng bộ JS↔Python & bảo mật nhanh (`F-15`, `F-19`, `F-20`, `F-26`, `F-30`):**
   - Escape `"` & `'` trong `escapeUpdateHtml()`; thay `window.lastStatus` trong `toggleAmbientMute()` bằng `appState === 'FOCUS'`.
   - Tách `app_mode == "movie"` khỏi `showReflectionModal`; đồng bộ nút thời lượng Tab 1 ↔ Tab 4; xử lý nút thoát 1-click vs giữ 3s; sửa `addBreakMinutes` toast & khai báo `currentTab`.
3. **Vá an toàn Script cập nhật & In-App Update (`F-02`, `F-12` phần JS/bat):**
   - Dùng `json.dumps(str(e))` khi báo lỗi update về JS; sửa `Cap_Nhat_Focus_Flow.bat` kiểm tra `%ERRORLEVEL%` và payload trước khi `taskkill` / `xcopy`; sửa `scripts/Build_FocusFlow.bat`.

### Đợt 2 — Ổn định lõi Backend, Thread, Win32 & Đường dẫn cài đặt
1. **Bảo toàn dữ liệu `config.json` & đường dẫn AppData (`F-01`, `F-11`, `F-04`):**
   - Triển khai `update_config(mutator)` giữ `_CONFIG_LOCK` xuyên suốt read-modify-write, bỏ fallback non-atomic, thêm `.bak` & sao lưu `.corrupt`.
   - Chuyển dữ liệu ghi (`config.json`, logs) về `%LOCALAPPDATA%\FocusFlow\`, dùng `sys._MEIPASS` cho `sounds`, thay `.app.pid` bằng Windows Named Mutex.
2. **Chuẩn hóa State Machine, Thread & Đồng hồ chính xác (`F-05`, `F-06`, `F-07`, `F-08`, `F-09`, `F-13`, `F-24`):**
   - Đặt `_state_lock` nhất quán cho `_timer_loop`, `_on_break_finished`, `apply_preset`, `set_custom_timer`, `extend_eyecare_work`.
   - Gắn `threading.Event` riêng cho `DistractionMonitor._worker_loop` + `_data_lock`.
   - Chuyển timer & cooldown sang `time.monotonic()` + `QueryUnbiasedInterruptTime` để hết trôi giờ và không lỗi khi Sleep/Hibernate hay qua `00:00`.
3. **Sửa Win32 64-bit, Multi-monitor & Logging (`F-10`, `F-21`, `F-25`, `F-28`):**
   - Khai báo đầy đủ `ctypes` `argtypes`/`restype` và `.ToInt64()`.
   - Phủ cửa sổ đen trên toàn bộ màn hình phụ khi Break; thêm `RotatingFileHandler` thay các `except Exception: pass` quan trọng.

### Đợt 3 — Tái cấu trúc tính năng & Refactor dài hạn
1. **Dọn dẹp code chết & tinh gọn luồng ghi chú (`F-22`, `F-32` + Feature Fit):**
   - Gỡ bỏ `focus_spotlight.py`, `rest_overlay.py`, `purity_report.py`, `trap_notebook.py`, `#purityReportModal`, badge/toast `"Sổ Xao Nhãng"`.
   - Bỏ popup Reflection 20s bắt buộc (hoặc tích hợp note nhẹ vào Tab Thống kê); thêm nút chuyển item BrainDump → MicroChecklist.
2. **Cải thiện trải nghiệm dùng hằng ngày (Feature Additions & Defaults):**
   - Thêm **System Tray** (thu xuống khay hệ thống khi đóng `X`), **Global Hotkeys** (`Mini HUD`, `BrainDump`, `Play/Pause`), tùy chọn **Soft Break vs Hardcore Break**, và thông báo nhẹ góc màn hình trước giờ nghỉ kèm nút `+5p`.
   - Tinh chỉnh `DistractionMonitor` giảm báo nhầm (grace period, snooze linh hoạt) và tách `browser_general` theo domain trong Tab Thống kê.
   - Đồng bộ lại tài liệu `docs/Huong_Dan_Su_Dung.md` theo phiên bản mới nhất.
