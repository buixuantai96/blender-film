@echo off
rem Chạy game "Linh - Cánh đồng": mở trình duyệt tới http://127.0.0.1:5173 rồi bật máy chủ cục bộ
cd /d "%~dp0"
if not exist node_modules call npm install
start "" http://127.0.0.1:5173
call npm run dev
