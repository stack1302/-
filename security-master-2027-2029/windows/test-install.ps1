$ErrorActionPreference = 'Stop'
$work = Join-Path $env:RUNNER_TEMP 'study install test'
Expand-Archive -LiteralPath '11-Collection/windows-server.zip' -DestinationPath $work
$env:LOCALAPPDATA = Join-Path $work 'profile'
New-Item -ItemType Directory -Path $env:LOCALAPPDATA | Out-Null
Copy-Item 11-Collection/catalog.json,11-Collection/materials.zip -Destination $work
& "$work\Install.cmd" --local
if ($LASTEXITCODE -ne 0) {throw 'Windows installer failed'}
$homePath = Join-Path $env:LOCALAPPDATA 'SecurityStudyDesk\current'
$server = Start-Process -FilePath (Get-Command python.exe).Source -ArgumentList 'collection.py serve --port 18765' -PassThru -WorkingDirectory $homePath
try {
    $root = 'http://127.0.0.1:18765'
    $ok = $false
    for ($i=0; $i -lt 20; $i++) {
        try { $state = Invoke-RestMethod "$root/health"; $ok = $true; break } catch { Start-Sleep -Milliseconds 500 }
    }
    if (!$ok -or $state.count -ne 16) {throw 'Health failed'}
    $rows = Invoke-RestMethod "$root/search?q=Linux"
    if ($rows.Count -lt 1) {throw 'Search failed'}
    if ((Invoke-WebRequest -UseBasicParsing "$root/").Content -notmatch 'study-search') {throw 'Index failed'}
    Invoke-WebRequest -UseBasicParsing "$root/materials.zip" -OutFile "$work/test.zip"
    if ((Get-FileHash "$work/test.zip").Hash -ne (Get-FileHash '11-Collection/materials.zip').Hash) {throw 'ZIP mismatch'}
    Write-Output "PASS - Windows install, HTTP, search, 16-file download on $([Environment]::OSVersion.VersionString)"
} finally {
    if (!$server.HasExited) {Stop-Process -Id $server.Id}
}
