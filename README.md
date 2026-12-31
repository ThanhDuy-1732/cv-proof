# cv-proof

Agent skill that checks every claim in a developer CV against real code and commits, then rewrites the CV for a job ad in Vietnamese and English without inventing numbers or experience.

Skill soát từng ý trong CV của lập trình viên với code và commit thật, rồi viết lại CV theo tin tuyển bằng tiếng Việt và tiếng Anh, không thêm con số hay kinh nghiệm không có nguồn.

## Cài / Install

```bash
npx skills add ThanhDuy-1732/cv-proof
```

Cần `git` và Python 3.9 trở lên, không cần thư viện ngoài. Đã thử trên macOS với Claude Code; agent và hệ điều hành khác chưa thử.

## Dùng / Use

Gọi skill kèm file CV và tin tuyển, ví dụ trong Claude Code:

```
/cv-proof cv.md job.txt
```

Agent sẽ hỏi repo nào đứng sau CV, loại repo (`public`, `private`, `employer`) và email bạn dùng để commit.

Kết quả nằm ở `~/.cv-proof/`: `evidence.json`, `report.md` và hai bản CV `*.final.md`.

Mỗi ý nhận một kết luận: `proven`, `partial`, `needs_you`, `confirmed`, `missing` hoặc `conflict`. Chỉ `proven`, `partial`, `confirmed` được vào CV mới.

## Riêng tư / Privacy

- Script không ghi vào repo của bạn và không gọi mạng.
- Nội dung mà agent đọc (CV, đoạn code đã che) **được gửi tới nhà cung cấp model** của agent bạn dùng.
- `safe_git.py` che khoá, mật khẩu, email và không mở `.env`. Việc che dựa trên mẫu nên có thể sót. Đừng coi đó là bảo đảm.
- Repo của công ty: chỉ dùng khi công ty cho phép đưa vào công cụ AI. Kể cả khi đó script chỉ in số tổng.
- Việc chặn repo công ty là để tránh làm nhầm, không phải ranh giới bảo mật: agent có quyền chạy lệnh trên máy bạn vẫn có thể đi vòng qua script.
- Cổng soát chỉ kiểm mã dẫn, con số và từ khoá. Bạn vẫn phải tự đọc lại CV.

## Phát triển / Development

```bash
python3 tests/try_it.py
```

Test tạo một repo mẫu bịa hoàn toàn trong thư mục tạm rồi xoá.

## License

MIT
