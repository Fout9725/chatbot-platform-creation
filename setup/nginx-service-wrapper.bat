@echo off
REM Wrapper for running Nginx as Windows service
REM Uses daemon off mode to keep the process alive for SCM
C:\nginx\nginx.exe -p C:\nginx -c conf\nginx.conf -g "daemon off;"
