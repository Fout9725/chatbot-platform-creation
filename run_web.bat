@echo off
cd /d "D:\WebApps\chatbot-platform"
set HOST=127.0.0.1
set PORT=8000
set UVICORN_WORKERS=4
set LOG_LEVEL=info
"D:\WebApps\chatbot-platform\.venv\Scripts\python.exe" server_wrapper.py
