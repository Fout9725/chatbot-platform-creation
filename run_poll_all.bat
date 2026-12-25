@echo off
cd /d D:\WebApps\chatbot-platform
echo [%date% %time%] Starting poll_all_bots.py >> D:\WebApps\chatbot-platform\poll_all_wrapper.log
D:\WebApps\chatbot-platform\.venv\Scripts\python.exe D:\WebApps\chatbot-platform\poll_all_bots.py >> D:\WebApps\chatbot-platform\poll_all_wrapper.log 2>&1
echo [%date% %time%] poll_all_bots.py EXIT CODE=%ERRORLEVEL% >> D:\WebApps\chatbot-platform\poll_all_wrapper.log
