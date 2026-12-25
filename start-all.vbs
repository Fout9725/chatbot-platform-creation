Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -ExecutionPolicy Bypass -File ""D:\WebApps\chatbot-platform\start-all.ps1""", 0, False
