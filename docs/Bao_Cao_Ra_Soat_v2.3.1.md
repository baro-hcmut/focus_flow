# BÁO CÁO RÀ SOÁT CHUYÊN SÂU v2.3.1 — CÁCH LY CHẾ ĐỘ, MÀU SẮC & TRẢI NGHIỆM THỰC TẾ

> **Phạm vi:** Rà soát chỉ đọc mã nguồn thực tế của bản `v2.3.1` tại `d:\Daily\Tool\Focus Flow\` (`main.py`, `src/distraction_monitor.py`, `src/productivity_toolkit.py`, `web/index.html`), đối chiếu trực tiếp với 2 ảnh chụp màn hình và phản hồi thực tế của người dùng.

---

## Phần 1: Xác minh 2 vấn đề bạn vừa báo & Nguyên nhân gốc rễ

### 1. Chế độ **Bảo Vệ Mắt** lại đếm Mục tiêu, cộng số ca học & ghi nhận Xao nhãng
Trên ảnh chụp Tab 1 (`Bảo Vệ Mắt`) và Tab 3 (`Thống Kê`), sau khi chạy 30 phút ở chế độ **Bảo Vệ Mắt** (mặc dù mô tả ghi rõ *"không ép mục tiêu, không chặn web"*), ứng dụng vẫn ghi nhận `Hôm nay: 1 ca (30 phút)`, cộng `Đọc sách: 30p 0s` và gắn nhãn `TikTok` / `Facebook` là `Xao nhãng`.

**Nguyên nhân gốc rễ đã xác minh trong mã nguồn:**
1. **Checklist vẫn chạy trong Bảo Vệ Mắt (`main.py:1305-1308`):** Trong `_timer_loop()`, `self.checklist.tick_active_task(delta_int)` chạy mỗi giây ở `STATE_FOCUS` mà **không kiểm tra `cur_mode == "study"`**.
2. **`DistractionMonitor` vẫn chạy ngầm (`main.py:1458, 1490, 1869, 2194, 2661`):** `start_timer()`, `toggle_pause()`, `_on_break_finished()`, `resolve_idle_return()` và `extend_eyecare_work()` đều gọi `self.distraction_monitor.start_monitoring()` mà **không kiểm tra `self.app_mode == "study"`**. Dù `barrier_enabled = False`, `_worker_loop` vẫn quét cửa sổ mỗi giây và lưu hết vào `usage_records` / `session_records` với nhãn `Xao nhãng`.
3. **Kết thúc chu kỳ Bảo Vệ Mắt vẫn cộng thành ca học & archive (`main.py:1567-1635`):** Trong `_on_focus_finished()`, code chỉ tách sớm `if app_mode == "movie": return`, nên `eyecare` rơi vào nhánh `else:` — cộng `completed_today += 1`, `total_focus_min += actual_minutes`, ghi vào `daily_history`, tính `get_session_purity_stats()`, lấy `checklist.get_session_tasks_breakdown()` và gọi `archive_completed_session()`.

### 2. Màu **Tập trung** & **Xao nhãng** trùng tông (khó phân biệt trên nền Hoa Anh Đào)
Trên ảnh Tab 3, thanh tỷ lệ `75% Tập trung` có màu **hồng nhạt** nằm sát cạnh **đỏ hồng** của Xao nhãng, rất khó nhìn và dễ nhầm lẫn.

**Nguyên nhân gốc rễ đã xác minh trong `web/index.html`:**
- **Biến ngữ nghĩa `--emerald*` bị ghi đè bởi màu trang trí theme (`--accent`):**
  - Trong JS `setCustomAccent()` (`web/index.html:13088-13091`) và các khối CSS `body.theme-lofi` (`:3164-3167`), `body.theme-cyberpunk` (`:4334-4336`), `body.theme-nordic` (`:4353-4355`), ứng dụng gán thẳng `root.style.setProperty('--emerald', cfg.accent)`.
  - Với theme **Hoa Anh Đào (`sakura`)**, mã `accent: '#818cf8'` (`:12589`) không có trong bảng `PALETTE_CONFIGS` (`:12812-12988`) nên fallback về `#f6a6b2` (hồng đào). `--emerald` biến thành hồng nằm ngay cạnh `--rose` (`#f43f5e` Xao nhãng).
  - **Vấn đề tương tự xảy ra ở 7/8 theme:**
    - `sakura` (`#f6a6b2`) / accent `#f472b6` / `#f43f5e`: màu Tập trung biến thành hồng hoặc **trùng 100% với màu đỏ Xao nhãng** (`#f43f5e`).
    - `twilight` (`#38bdf8`) / `cyber` (`#00f3ff`) / `snow` (`#7dd3fc`): màu Tập trung biến thành xanh dương/cyan, **trùng với màu Học trực tuyến (`--cyan`)**.
    - `lanterns` (`#f59e0b`) / `fireplace` (`#f59e0b`) / `#f4d35e`: màu Tập trung biến thành vàng cam, **trùng với màu Tạm dừng / Nghỉ ngơi (`--amber`)**.
    - Chỉ duy nhất `aurora` (`#10b981`) là giữ đúng màu xanh lá Tập trung.

---

## Phần 2: Toàn bộ lỗi tương tự & lỗi UX/hiển thị phát hiện thêm

| Nhóm | P0 | P1 | P2 | Tổng |
| :--- | :---: | :---: | :---: | :---: |
| **A. Rò rỉ chéo giữa 3 chế độ (`study` / `eyecare` / `movie`)** | 4 | 9 | 3 | **16** |
| **B. Màu sắc, Nút rỗng `[   ]`, Tràn/Cắt chữ & Hạt đè chữ** | 5 | 5 | 2 | **12** |
| **C. Luồng thao tác, Cài đặt & Tính năng mới v2.3.1** | 1 | 6 | 7 | **14** |
| **Tổng cộng (đã gộp trùng lặp)** | **10** | **20** | **12** | **42** |

### A. Nhóm Rò rỉ chéo chế độ (`study` / `eyecare` / `movie`)
1. **[P0] Checklist chạy & trừ thời gian trong `eyecare` / `movie`** ([main.py:1305-1308, 1615, 2184, 2450](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1305-L1308)): `tick_active_task`, `deduct_active_time`, `get_session_tasks_breakdown` và `get_analytics_bundle` chưa lọc `app_mode == "study"`.
2. **[P0] `DistractionMonitor` theo dõi, phân loại Xao nhãng & archive trong `eyecare` / `movie`** ([main.py:1458, 1490, 1609-1631, 1869, 2194, 2661](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1458)): Cần chặn hoàn toàn `start_monitoring()` và `archive_completed_session()` khi `app_mode != "study"`; đồng thời `Api.set_feature_toggle("friction_barrier_enabled", ...)` (`:2559`) không được bật `barrier_enabled` khi đang ở `eyecare`/`movie`.
3. **[P0] Cộng `completed_today`, `total_focus_min`, `daily_history` & `current_session` trong `eyecare`** ([main.py:1568-1607, 1819](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1568-L1607)): Cần tách riêng `eyecare` khỏi thống kê Study.
4. **[P0] Lệch trạng thái `currentAppMode` vs `currentMode` & ghi đè `focus_duration` khi dùng `movie` (`F9`)** ([main.py:1126, 1557-1566, 2478](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1126), [web/index.html:7088, 7595, 8475-8484](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L8475-L8484)): Chọn `Giải lao tự do` khi đang đứng ở `Bảo Vệ Mắt` bị JS hiểu nhầm vẫn là `eyecare`; thoát `movie` bằng nút Preset/Tab 1 không đổi `app_mode` về `"study"`.
5. **[P1] Nhắc nhở của Study (50% giữa ca, 3 phút cuối, cảnh báo 60s, 20-20-20) bắn nhầm chế độ** ([main.py:1356-1392](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1356-L1392), [web/index.html:8383, 8410](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L8383)): `halfway`/`wrapup` đang bắn cả ở `eyecare`/`movie`; cảnh báo 60s & 20-20-20 bắn cả trong `movie`.
6. **[P1] `extend_eyecare_work(5)` ghi đè `total_target_seconds = 300`, bật lại monitor & bắn cả 3 Study nudge** ([main.py:2643-2664](file:///d:/Daily/Tool/Focus%20Flow/main.py#L2643-L2664)).
7. **[P1] Hardcode `"50/10"`, `"50 phút"`, `"10 phút"` trên UI Eye Care** ([web/index.html:6756, 8488, 8503, 8578, 8586, 8648](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L8488)): Dù đã chọn `30/5'` hoặc `45/5'`, tiêu đề trên cùng (`#headerCycleInfo`), dial, nút chính, Mini HUD và modal hết giờ vẫn hiện `50/10` / `50 phút` / `10 phút`.
8. **[P1] `#customTimerModal` mở từ Eye Care vẫn hiện tiêu đề/preset Học tập & mục tiêu số ca `#modalTarget*`** ([web/index.html:6319-6373, 7464-7477](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L6319-L6373)), và footer `.bottom-bar` vẫn hiện số ca học khi đang ở Eye Care ([web/index.html:6305-6313, 8659-8665](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L8659-L8665)).
9. **[P2] `#vinylPhaseBadge` hardcode `"CHILL STUDY"`** ở mọi chế độ ([web/index.html:5780](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L5780)); đổi preset Tab 4 lúc đang chạy Eye Care bật `window.confirm` **2 lần liên tiếp** ([web/index.html:9132-9149](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L9132-L9149)).

### B. Nhóm Màu sắc, Nút rỗng, Tràn/Cắt chữ & Hạt đè chữ (`web/index.html`)
1. **[P0] Ô chữ nhật đen rỗng `[     ]` thay cho `<kbd>Space</kbd>` trong `#btnMainAction`** ([web/index.html:545-555, 4048-4052, 5795-5799](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L4048-L4052)): Rule `body.theme-lofi .btn-hero-primary kbd` ghi đè chữ tối `--accent-contrast` (`#181224`) lên nền đen mờ `rgba(0,0,0,0.25)` của nút tối, làm chữ `"Space"` biến mất thành ô đen rỗng trên ảnh chụp.
2. **[P0] Chữ nút CTA `.btn-hero-primary` tối thẫm trên nền tối ở 7/8 Curated Themes** ([web/index.html:4033-4041, 5086-5318](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L4033-L4041)): Chỉ mỗi `sakura` đặt `color: #ffffff !important`; 7 theme còn lại giữ chữ đen/tối trên nền nút xanh đậm/nâu đậm/tím đậm, và `!important` còn đè cả nút modal.
3. **[P0] Chip âm thanh đang chọn (`.ambient-chip.active`) bị chữ đen trên nền tối** ([web/index.html:4008-4014, 4946-4951, 5091-5319](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L4946-L4951)): Các theme viết nhầm selector `.ambient-pill.active` thay vì `.ambient-chip.active`, khiến rule `.ambient-chip` ghi đè nền tối trong khi chữ vẫn dùng `--accent-contrast` tối.
4. **[P0] `.bottom-bar` cắt cụt `⚡ Sổ Ý Tưởng (Ctrl+Shift+D)` ở mép phải & lỗi `.footer-actions-right`** ([web/index.html:100, 2051-2077, 6305-6313, 7176-7188](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L2051-L2077)): Khi ở Tab 3 (`Đang mở báo cáo Web/App`) hoặc số ca/phút dài, `#footerStatsLabel` thiếu `min-width: 0; overflow: hidden; text-overflow: ellipsis`, đẩy nút bên phải ra ngoài `520px` như ảnh Tab 3. Ngoài ra `switchTab` tìm `.footer-actions-right` (không tồn tại) thay vì `.footer-action-link`.
5. **[P0] `#lofiAmbientCanvas` (hoa anh đào/hạt nền) vẽ đè lên chữ & `.bottom-bar`** ([web/index.html:1378, 2051, 5558, 10489-10607](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L5558)): Canvas có `position: fixed; z-index: 0`, còn `.bottom-bar` và `.main-workspace` là `position: static` không có `z-index` nên bị vẽ ở tầng dưới canvas — cánh hoa sáng trôi đè trực tiếp lên văn bản và thanh footer.
6. **[P1] Tràn/cắt chữ ở nhiều chỗ tại chiều rộng mặc định `520px`:**
   - `.titlebar` tràn khi hiện nút cập nhật + tên theme dài / Eye Care ([web/index.html:1182-1281, 5619-5671](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L1182-L1281)).
   - `#btnMainAction` trong Eye Care `BREAK` bị cắt chữ `"Xong nghỉ mắt, tiếp tục dùng máy"` ([web/index.html:8544](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L8544)).
   - `.tab-dock` chật với nhãn `"Thống Kê Web/App"` ([web/index.html:1308-1361, 5674-5692](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L5674-L5692)).
   - Header Tab 2/3 bị ép khi bật nút `"Bấm lần nữa để xóa hết"` và `.app-info-line` đẩy nút `Xao nhãng ⇄` khi tên domain dài ([web/index.html:5908-5949, 7733, 8096](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L8096)).
   - Text cũ/lệch: `#titlebarUpdateText` mang placeholder `"Cập nhật v1.1"` (`:5643`), Tab 4 vẫn mô tả `"5 phong cách nghệ thuật..."` (`:6050`) thay vì 8 chủ đề, footer ghi `Ctrl+Shift+D` khác Settings `Ctrl+Alt+D`.
7. **[P2] Lỗi thẩm mỹ phụ:** Trộn cứng `#10b981` với `var(--emerald-light)` (`:1027-1031, 7813, 8516`), biến `--accent-primary`/`--bg-card`/`--text-primary` chưa định nghĩa (`:6292, 6513, 6763`), `#reflectionPurityCard` giữ khung xanh khi điểm `< 75%` (`:6725, 8885`), Mini HUD nền cứng `#0e2d5c` & cắt nút ở `240px` (`:174, 213`).

### C. Nhóm Luồng thao tác & Tính năng mới ở v2.3.1
1. **[P0/P1] Cảnh báo trước giờ nghỉ 60s (`+5 phút`) biến mất hoàn toàn khi dùng Mini HUD** ([web/index.html:154-156, 6977-7014](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L154-L156)): `#toastContainer` bị ẩn bởi `body.mini-mode .toast-container { display: none !important }`.
2. **[P1] `sound_enabled = false` nhưng Lofi vẫn phát & bấm `Nghe thử` vẫn báo toast giả** ([web/index.html:6254-6278, 9242, 11193-11256](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L6254-L6278)).
3. **[P1] `enforcement_mode = "lock"` + `hardcore_mode = true` mâu thuẫn** ([main.py:1680-1684](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1680-L1684)): Khóa Windows xong return sớm nên không phủ fullscreen/blackout sau khi mở khóa lại, dù UI vẫn hiện giữ 3s và chặn `Alt+F4`.
4. **[P1] `barrier_auto_focus = false` khi đang ở Mini HUD làm `#frictionModal` mở ngầm dưới CSS `display: none`** ([main.py:1394-1420](file:///d:/Daily/Tool/Focus%20Flow/main.py#L1394-L1420), [web/index.html:148-156](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L148-L156)).
5. **[P1] BrainDump `→ Checklist` xóa lạc quan không kiểm tra `res === "ok"`** và vẫn hiện ở Eye Care / note đã hoàn thành ([web/index.html:7811-7826](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L7811-L7826)).
6. **[P1] Soft Break bấm `X` / `Alt+F4` ẩn xuống Tray nhưng để kẹt màn đen `TopMost` trên màn hình phụ** ([main.py:693-712, 1723-1745](file:///d:/Daily/Tool/Focus%20Flow/main.py#L693-L712)).
7. **[P1] Phím tắt toàn cục `Ctrl+Alt+M` đụng độ listener JS (`ctrlKey || altKey`) & vượt mặt modal đang mở** ([web/index.html:7037](file:///d:/Daily/Tool/Focus%20Flow/web/index.html#L7037), [main.py:995-1023](file:///d:/Daily/Tool/Focus%20Flow/main.py#L995-L1023)).
8. **[P1] Tab 3 Analytics: `Xao nhãng ⇄` (`reclassify_item`) sửa `Tổng cả ngày` không đồng bộ `Theo từng ca` và ngược lại** ([src/distraction_monitor.py:619-662](file:///d:/Daily/Tool/Focus%20Flow/src/distraction_monitor.py#L619-L662)).
9. **[P2] Các điểm UX khác:** System Tray `Tạm dừng` trong Soft Break làm kẹt Rest Overlay & nút `Thu gọn Mini HUD` bị đảo ngược khi đang ở Mini Mode ([main.py:768-808](file:///d:/Daily/Tool/Focus%20Flow/main.py#L768-L808)); bộ lọc `Học tập (0)` / `Xao nhãng (0)` ở Tab 3 hiện khung trắng không empty-state (`web/index.html:8222`); `#reflectionModal` không reset `selectedRating` giữa các ca (`:8869`); Tab 4 `.btn-hero-ghost` giãn ép text ở `480px`, `start_with_windows` cập nhật lạc quan khi lỗi Registry, và phụ thuộc `friction_barrier_enabled` không dim các mục con; `#btnEmergencyUnlock` chưa hỗ trợ giữ phím `Space`/`Enter`.

---

## Phần 3: Kế hoạch sửa gọn cho bản `v2.3.2`

1. **Cách ly triệt để 3 chế độ (`study` / `eyecare` / `movie`):**
   - Chỉ tick `MicroChecklist`, bật `DistractionMonitor`, cộng `completed_today`/`total_focus_min`/`daily_history`, lưu `archive_completed_session` và hiển thị Study nudges (`halfway`/`wrapup`) khi `app_mode == "study"`.
   - Tách `movie_duration` khỏi `focus_duration`, sửa `apply_preset` / `closeMovieFinishedModal` / `switchAppMode` để đồng bộ `currentAppMode` và `currentMode`.
   - Sửa `extend_eyecare_work`, xóa hardcode `"50/10"`/`"50 phút"`/`"10 phút"`, thích ứng `#customTimerModal` & `.bottom-bar` theo chế độ đang chọn.
2. **Tách hoàn toàn màu ngữ nghĩa khỏi màu theme + Dọn lỗi hiển thị:**
   - Tạo bộ token cố định `--sem-focus` (`#10b981`), `--sem-online` (`#06b6d4`), `--sem-distract` (`#f43f5e`), `--sem-warn` (`#f59e0b`); bỏ ghi đè `--emerald*` trong CSS & `setCustomAccent()`, thêm `#818cf8` vào `PALETTE_CONFIGS`.
   - Sửa `#btnMainAction kbd` (`[     ]`), chữ `.btn-hero-primary` trên 7/8 theme, `.ambient-chip.active`, xếp tầng `z-index` cho `#lofiAmbientCanvas` nằm dưới `.main-workspace`/`.bottom-bar` (mờ bớt ở Tab 2/3/4), chống cắt chữ ở `.bottom-bar`, `.titlebar`, `.tab-dock`, `.app-info-line`, và đồng bộ màu nền Mini HUD theo theme.
3. **Hoàn thiện luồng tương tác v2.3.1:**
   - Hiện nhắc 60s (`+5p`) và cảnh báo nhẹ ngay trên Mini HUD khi đang thu gọn; đồng bộ `reclassify_item` giữa Ngày và Ca; xử lý `sound_enabled` thống nhất; đóng màn đen phụ khi Soft Break ẩn xuống Tray; sửa `Ctrl+Alt+M`, `→ Checklist` và các polish ở Tab 4 Settings.
4. **Đóng gói & phát hành `v2.3.2`:** Build lại `Setup.exe` + `Windows.zip`, kiểm thử đầy đủ rồi đẩy lên GitHub Release `v2.3.2`.
