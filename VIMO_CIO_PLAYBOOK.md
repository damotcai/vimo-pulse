# VĨ MÔ PULSE × BCTC × Wyckoff Pro — Playbook Tư duy Đầu tư & Kiến trúc Agent

> Tài liệu này lưu giữ toàn bộ **triết lý đầu tư**, **luật chấm điểm** và **chuẩn kỹ thuật ECC** của dự án `VĨ MÔ PULSE` (live tại `https://damotcai.onrender.com/`, repo `https://github.com/damotcai/vimo-pulse`).

## 1. Khung Tư duy Đầu tư Top-Down 5 Tầng
1. **Vĩ mô Mỹ & FOMC Event Shock Guard (`event_risk_engine.py`)**:
   - Đếm ngược sự kiện lãi suất Fed (FOMC) kết hợp xác suất tăng lãi suất CBOT FedWatch.
   - Cơ chế phạt phi tuyến + siết trần tỷ trọng cổ phiếu tự động trước cú sốc lãi suất lớn.
2. **Địa chính trị, Chiến tranh & Petrodollar (`geopolitics_engine.py`)**:
   - Quét trực tuyến 7 chỉ báo toàn cầu: Dầu Brent (`BZ=F`), WTI (`CL=F`), Vàng (`GC=F`), DXY (`DX-Y.NYB`), Đồng (`HG=F`), ETF Quốc phòng (`ITA`) và Năng lượng (`XLE`).
   - **Nguyên tắc 2 lớp Mức × Đà (`Level × Momentum` — từ v17)**: Phân biệt rõ *Dầu cao + Đang tăng sốc* (`🔴 XẤU`) với *Dầu còn cao nhưng Đang hạ nhiệt sâu ≥ 8% trong 20 phiên* (`🟠 CẢNH BÁO / HẠ NHIỆT`) để không báo xấu oan.
   - Ánh xạ trực tiếp sang ngành hưởng lợi (`GAS, PVS, PVD, HAH, PVT, Vàng SJC, SAB`) và nhóm chịu áp lực (`VJC`, nhóm nhạy lãi suất).
3. **Nội tại Việt Nam & Cầu truyền dẫn 3 nấc Lãi suất (`macro_fetcher.py`, `vn_rates_sector_engine.py`)**:
   - Tỷ giá USD/VND 3 tầng (VCB vs Tự do vs Trần NHNN), Lãi suất liên ngân hàng (ON/1W), Vàng SJC vs Thế giới, PMI sản xuất VN.
   - **Cầu truyền dẫn 3 nấc Lãi suất VN**: (1) Biểu tiết kiệm niêm yết tại quầy 28 NHTM (Big4 vs TMCP) → (2) Huy động thực tế/Online (`+0.6%`) → (3) Lãi suất cho vay thả nổi BĐS (`+3.8% NIM`) đối chiếu trực tiếp với lịch sử ngành `VNREAL` (BĐS), `VNFIN` (Bank/CK), `VNMAT` (Thép/VLXD), `VNCONS` (Tiêu dùng). Ngưỡng sinh tử BĐS: `<9%` Dễ thở · `9–10.5%` Siết dòng tiền · `>11%` Báo động đỏ.
4. **Sức khỏe VN-Index & Bẫy Kéo trụ (`cio_diagnosis.py`)**:
   - Đối chiếu Độ rộng HOSE (Mã Tăng vs Giảm), Phái sinh VN30F1M Basis, Dòng tiền Khối ngoại để phát hiện sớm "Xanh vỏ Đỏ lòng".
5. **Bản đồ Tư duy 3 Tầng & 3 Việc Cần Làm Hôm Nay (`static/mindmap_module.js`)**:
   - Mở web vào thẳng màn hình Bản đồ Tư duy: 3 giây nắm trạng thái **TỐT / THẬN TRỌNG / BÁO XẤU**, đọc ngay **3 Việc Cần Làm Hôm Nay** (Tỷ trọng · Sự kiện · Chọn mã), bấm mở nhánh để xem giải thích tiếng Việt bình dân và nhảy 1-click tới biểu đồ gốc / BCTC / Wyckoff.

## 2. Kiến trúc Hệ thống & Lưu trữ Vĩnh viễn
- **Backend Python Modular**: `server.py`, `macro_fetcher.py`, `db_store.py`, `security_utils.py`, `event_risk_engine.py`, `geopolitics_engine.py`, `cio_diagnosis.py`, `bctc_macro_engine.py`, `wyckoff_engine.py`, `fusion_engine.py`.
- **Database 2 tầng**: SQLite WAL cục bộ (L1) đồng bộ bất đồng bộ lên **Turso Cloud SQLite** (L2 — Singapore) để không mất lịch sử khi Render Free khởi động lại.
- **Tự động hóa**: GitHub Actions CI (`ECC Verification CI` trên `ubuntu-24.04`) + Cron gửi bản tin sáng 08:30 VN qua Telegram (`.github/workflows/morning-brief.yml`).

## 3. Quy chuẩn Phát triển & Kiểm thử ECC (Agent Rules)
- Mọi tính năng mới phải tách thành module độc lập + có unit test riêng trong `tests/`.
- Trước khi upload bản mới luôn chạy đủ: `py_compile`, `node --check`, `unittest` (100% PASS), Static Security Gate, live data schema check, bump `?v=` & `sw.js`, và kiểm tra trực quan live `0` lỗi console.
