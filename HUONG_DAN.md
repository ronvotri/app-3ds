# 3DS AI Movie Converter — v0.1.1 (bản thử nghiệm)

Công cụ Windows 10/11 64-bit. Một giao diện tiếng Việt chạy cục bộ trên trình duyệt:
- Phim 2D → hai góc nhìn lập thể bằng AI iw3 (động cơ của nagadomi/nunif).
- Phim 3D có sẵn → chọn Full SBS hoặc Half SBS, không chạy AI lại.
- Hàng đợi, độ sâu, mô hình AI, phụ đề, track âm thanh, CRF, giới hạn 24/30 fps, thư mục xuất.
- New 3DS: MKV 800×240, H.264 8-bit yuv420p, AAC stereo, CFR, metadata `stereo_mode=left_right`.
- Old 3DS: tùy chọn thử nghiệm MKV 400×240 MPEG-4, giảm tải giải mã. Trên 2DS không có màn hình lập thể.

## Cài đặt một lần

1. Giải nén toàn bộ ZIP vào một thư mục có đường dẫn ngắn, ví dụ `D:\3DSMovie`. Không chạy file BAT bên trong ZIP. Windows có thể đánh dấu các script tải về; đọc nội dung bằng Notepad và chỉ cho phép chạy nếu tin cậy nguồn. Nếu thuộc tính ZIP có mục Unblock, có thể mở khóa ZIP trước khi giải nén. Không tắt Defender, SmartScreen hoặc đổi chính sách PowerShell toàn hệ thống.
2. Chạy `SETUP.bat`. Chọn **1** để tải bộ cài iw3/nunif chính thức. Làm theo hướng dẫn của bộ cài gốc. Chọn **2** nếu đã có thư mục nunif-windows (chứa `python` và `nunif`); chọn **3** nếu chỉ muốn chuyển SBS bằng Python 3.10+ sẵn có, không dùng AI.
3. Khi được hỏi về FFmpeg, chọn **1** để tải bản Windows GPL từ FFmpeg-Builds, hoặc **2** để dùng thư mục `bin` đã có cả `ffmpeg.exe` và `ffprobe.exe` (cần libass/libx264).
4. Khi báo `Setup complete`, chạy `START.bat`. Trình duyệt sẽ mở giao diện; kiểm tra FFmpeg và AI iw3 ở góc trên. Dấu kiểm cho AI chỉ xác nhận vị trí runtime, không đảm bảo mô hình đã chạy thành công. Giữ cửa sổ console mở trong quá trình sử dụng.

**Lưu ý:** ZIP chỉ chứa ứng dụng và mẫu thử; không đóng gói Python, FFmpeg, PyTorch, mô hình AI hoặc CIA. Bộ cài gốc có thể cần tải nhiều GB và Microsoft Visual C++ Redistributable x64. Cần mạng cho thiết lập và tải mô hình lần đầu. Không cần tải phim lên mạng. CUDA/XPU và các GPU khác phụ thuộc bản PyTorch/nunif đã cài. CPU dùng được nếu iw3 hỗ trợ cấu hình, nhưng có thể rất chậm. Đây không phải file EXE đã ký hay bản phát hành đã kiểm thử trên Windows.

## Thử ngay trước khi dùng AI

Bản ZIP thử nghiệm có đoạn 5 giây do công cụ tạo, không chứa phim thương mại. Khi tải mã nguồn từ GitHub, chạy `python sample/generate_sample.py` (có FFmpeg trong PATH, hoặc truyền đường dẫn ffmpeg.exe) để tạo video đầu vào rồi chuyển bằng app; các file video không được commit:
- `SBS_TEST.mp4`: video Full SBS đầu vào.
- `SBS_TEST.vi.srt`: phụ đề tiếng Việt.
- `SBS_TEST_3DS_3D.mkv`: file đã chuyển đổi và kiểm tra bằng FFmpeg trên Linux.

Có thể chép trực tiếp file MKV mẫu sang máy 3DS để kiểm tra trình phát. Hoặc thêm MP4 vào app, chọn **Phim 3D Full SBS có sẵn**, New 3DS, bấm Lưu thiết lập rồi Bắt đầu hàng đợi.

## Chuyển phim 2D sang 3D

1. Thêm phim, chọn **Phim 2D → AI tạo 3D**.
2. Chọn cấu hình Anime / hoạt hình (độ nổi 2.0, depth resolution 384, tắt EMA) hoặc Phim người đóng (độ nổi 1.8, depth resolution 256, EMA 0.9/30). Cả hai dùng mlbw_l2s, stereo width 800, convergence 0.25. Có thể chỉnh độ nổi. Tùy chỉnh giữ cấu hình v0.1.0. Đây là preset thử nghiệm, chưa đo chất lượng thực tế.
3. Mô hình mặc định Depth Anything V2 Small (`Any_V2_S`); có lựa chọn thử nghiệm VDA_Stream_S (không ép EMA); chọn Tự nhận diện GPU/CPU. Có tùy chọn tiết kiệm VRAM. Chọn CPU nếu không có GPU được runtime hỗ trợ.
4. Để 24 fps, CRF 20, giữ tỉ lệ. Chọn phụ đề UTF-8 (ưu tiên `TenPhim.vi.srt`, `TenPhim.srt`), âm thanh và nơi xuất. SRT/ASS 2D được chuyển thành SRT và ghi chữ vào cả hai mắt; không giữ nguyên hiệu ứng ASS, không tự dịch phụ đề.
5. **Chỉ xuất 10 giây đầu để thử trên máy** → Lưu thiết lập → Bắt đầu hàng đợi. Lần AI đầu tiên có thể tải thêm mô hình. Nếu video thử ổn, bỏ chọn chế độ test, Lưu, Chạy lại, rồi Bắt đầu hàng đợi.
6. File thành phẩm mang tên `TenPhim_3DS_3D.mkv`. Nếu đã tồn tại, thêm số thứ tự để không ghi đè. Hàng đợi được lưu vào `data/queue.json`; nếu dừng giữa phim thì cần chạy lại phim đó từ đầu. Nhật ký nằm trong `data/`.

Để chuyển phim 3D SBS đã có, chọn đúng Full SBS hoặc Half SBS thay vì AI. Nếu chiều sâu bị đảo, chọn Đảo thứ tự mắt. Nếu muốn dùng chung cài đặt cho tất cả, chọn Áp dụng cho cả hàng đợi (phụ đề, track tiếng và nơi lưu vẫn riêng từng phim).

## Xem trên 3DS

Cài Video Player for 3DS v1.8.0 bằng FBI:
https://github.com/Core-2-Extreme/Video_player_for_3DS/releases/download/v1.8.0/Video_player_for_3DS.cia

Chép MKV vào thẻ nhớ FAT32, ví dụ thư mục `Movies`. Mở trình phát, vào **Settings → LCD → Screen mode → 3D hoặc Auto**, chọn video, gạt thanh 3D lên. Trình phát dùng giải mã phần mềm cho video 3D; nếu cần, tắt HW decoder. Nếu video giật hoặc Processing video, giảm FPS, tăng CRF, thử chế độ Old 3DS. File từ 4 GiB trở lên không thể chép vào FAT32; ứng dụng có cảnh báo, chưa tự chia phim.

## Nếu gặp lỗi

- Thiếu FFmpeg/FFprobe hoặc AI iw3: chạy lại SETUP.bat. Nếu đã cài iw3, chọn 2 và chỉ đến thư mục chứa python và nunif. Tải VC++ x64 chính thức nếu upstream yêu cầu.
- Nếu không mở trình duyệt, copy URL localhost trong cửa sổ START vào Chrome/Edge. Không đưa URL có token phiên cho người khác.
- AI báo CUDA hết bộ nhớ: bật Tiết kiệm VRAM, chọn model nhỏ hoặc CPU; chạy lại. Kiểm tra driver GPU và cấu hình PyTorch bằng công cụ gốc trước.
- Phụ đề lỗi font: lưu SRT bằng UTF-8. App dùng Arial và libass; có thể dùng font thay thế nếu máy không có Arial. ASS 3D tạo sẵn không phải đầu vào được hỗ trợ.
- Mở Nhật ký để xem chi tiết. Không xóa thư mục tạm `.3dswork_*` khi đang chạy. Nếu máy bị tắt đột ngột, có thể xóa thư mục tạm sót lại khi ứng dụng đã đóng.
- Công cụ AI ước lượng chiều sâu, có thể bị viền méo, nhấp nháy, không chính xác như phim 3D được quay bằng hai camera. Giảm độ sâu nếu khó chịu. Mỗi nguồn phim có thể cần thiết lập khác nhau.

## Nguồn và credit

- AI iw3/nunif (nagadomi, MIT): https://github.com/nagadomi/nunif/tree/master/iw3
- Cài đặt chính thức: https://github.com/nagadomi/nunif/blob/master/windows_package/docs/README.md
- FFmpeg-Builds: https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases
- Video Player for 3DS (Core-2-Extreme): https://github.com/Core-2-Extreme/Video_player_for_3DS
- Tham khảo ý tưởng preset và giao diện hàng đợi của New3DS 3D Converter (nickky9x): https://github.com/nickky9x/New3DS-3D-Converter

Bản này là trình điều phối riêng, gọi iw3 và FFmpeg qua subprocess, không fork/đóng gói lại mã nguồn của các dự án trên. Các phần phụ thuộc, mô hình và trình phát áp dụng giấy phép riêng của tác giả; kiểm tra giấy phép trước khi phân phối mô hình hoặc sử dụng thương mại.

## Tài liệu tham khảo bổ sung

- Tài liệu cấu hình iw3 do người dùng cung cấp (29/11/2026): tham khảo cấu hình Anime và Phim người đóng. Giữ mặc định độ nổi thấp hơn (2.0/1.8 thay cho 3.0/2.5) để kiểm thử trên màn hình nhỏ. Không mặc định model Any_V2_K_B vì trọng số giới hạn giấy phép và cần tải riêng. Tốc độ FPS/VRAM trong tài liệu chưa được kiểm chứng. Không giả định CUDA là bắt buộc.
- Chuẩn hóa phim 2D về H.264 8-bit, tối đa 1280×720 (chế độ CPU/ít VRAM: 640×480), không phóng to nguồn thấp. Nguồn đã có hardsub có thể biến dạng chữ; ưu tiên nguồn sạch + SRT/ASS 2D. Resume chỉ bỏ qua file đã hoàn tất, không phải tiếp tục từ frame đang dở.

## Tình trạng kiểm thử

Xem `QA_REPORT.txt`. Chưa xác nhận mô hình AI thực tế, cài đặt native Windows và phát video trên 3DS vật lý. Dùng mẫu 5 giây trước khi xử lý phim dài hoặc chia sẻ cho cộng đồng.
