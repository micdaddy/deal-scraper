$proj = Split-Path -Parent $PSScriptRoot
$sdk = "E:\_LOCAL_AI_SDK"
$py = Get-PSDrive -PSProvider FileSystem | ForEach-Object { Join-Path $_.Root "_ENGINES\ComfyUI\venv\Scripts\python.exe" } | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $py) { $py = "python" }

Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and (
        $_.CommandLine -match 'deal_scraper\.py' -or
        $_.CommandLine -match 'prebake_deal_voice\.py' -or
        $_.CommandLine -match 'Get-DealScraper\.ps1'
    )
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

$dashPort = 8090; $pf = Join-Path $HOME ".local_sdk\ports.json"; if (Test-Path $pf) { try { $dashPort = [int](Get-Content $pf -Raw | ConvertFrom-Json).dashboard.port } catch {} }
if ((Test-Path $sdk) -and -not (Test-NetConnection 127.0.0.1 -Port $dashPort -InformationLevel Quiet)) {
    Start-Process $py -WorkingDirectory $sdk -ArgumentList "-m","local_sdk","ui","--port","$dashPort","--no-browser" -WindowStyle Hidden
    Start-Sleep -Seconds 2
}

$jsonOut = Join-Path $proj "dashboard\deal_scraper.json"
& $py (Join-Path $proj "scraper\deal_scraper.py") $jsonOut
$tpl = Get-Content (Join-Path $proj "dashboard\deal_scraper.html") -Raw -Encoding UTF8
$htmlOut = Join-Path $proj "dashboard\deal_scraper_live.html"
$rawObj = Get-Content $jsonOut -Raw -Encoding UTF8 | ConvertFrom-Json
$itemsJson = if ($rawObj.PSObject.Properties["items"]) { $rawObj.items | ConvertTo-Json -Depth 8 -Compress } else { Get-Content $jsonOut -Raw -Encoding UTF8 }
$liveHtml = $tpl.Replace("__DATA_JSON__", $itemsJson)
$liveHtml | Set-Content $htmlOut -Encoding UTF8

# Keep _LOCAL_AI_SDK dashboard synced for http://127.0.0
if (Test-Path (Join-Path $sdk "tools\dashboards")) {
    Copy-Item $jsonOut (Join-Path $sdk "tools\dashboards\deal_scraper.json") -Force
    Copy-Item $htmlOut (Join-Path $sdk "tools\dashboards\deal_scraper_live.html") -Force
}

if (Test-Path $sdk) {
    $env:PYTHONPATH = $sdk
    Start-Process $py -WorkingDirectory $sdk -ArgumentList (Join-Path $proj "scraper\prebake_deal_voice.py") -WindowStyle Hidden
}
