# SSH tunnel: local localhost:11434 -> Ollama on dw-server.
# Reconnects automatically 5 seconds after a disconnect. Press Ctrl+C to stop.
# (ASCII only: Windows PowerShell 5.1 misreads UTF-8 files without a BOM.)
while ($true) {
    Write-Host "$(Get-Date -Format 'HH:mm:ss') connecting tunnel to dw-server (localhost:11434)..."
    ssh -N -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes -L 11434:127.0.0.1:11434 dw-server
    Write-Host "$(Get-Date -Format 'HH:mm:ss') tunnel closed, reconnecting in 5 seconds"
    Start-Sleep -Seconds 5
}
