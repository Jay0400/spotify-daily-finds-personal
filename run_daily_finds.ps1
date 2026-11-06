# Runs daily_finds.py and keeps a log. Windows Task Scheduler calls this every morning
# (task name: "Spotify daily finds"). Safe to run by hand too.
Set-Location $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force "finds_log" | Out-Null
$log = Join-Path "finds_log" "scheduled.log"
"===== $(Get-Date -Format 'yyyy-MM-dd HH:mm') =====" | Out-File $log -Append -Encoding utf8
& "$PSScriptRoot\.venv\Scripts\python.exe" -u daily_finds.py *>&1 | Out-File $log -Append -Encoding utf8
