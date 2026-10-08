```bash
$pids = (netstat -ano | Select-String ':8765\s.*LISTENING') -replace '.*\s(\d+)$','$1' | Sort-Object -Unique
$pids | ForEach-Object { Stop-Process -Id ([int]$_) -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
Start-Process -FilePath "D:\Projects\StatisticsDesktop\engine\.venv\Scripts\python.exe" `
  -ArgumentList "main.py","--port","8765" `
  -WorkingDirectory "D:\Projects\StatisticsDesktop\engine" `
  -RedirectStandardOutput "C:\Users\USER\AppData\Local\Temp\opencode\engine.out.log" `
  -RedirectStandardError  "C:\Users\USER\AppData\Local\Temp\opencode\engine.err.log" `
  -WindowStyle Hidden
```