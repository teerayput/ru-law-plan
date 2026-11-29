# Dev helper: run the app in headless Edge.
#   .\extract\headless.ps1 -Mode dom  -Page "index.html?test" -Out dom.html
#   .\extract\headless.ps1 -Mode shot -Page index.html -Width 375 -Height 2400 -Out mobile.png
param(
  [ValidateSet("dom", "shot")] [string]$Mode = "dom",
  [string]$Page = "index.html",
  [int]$Width = 1200, [int]$Height = 900,
  [string]$Out = "out.html",
  [string]$Dir = (Join-Path $env:TEMP "rulaw_test")
)
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
New-Item -ItemType Directory -Force -Path $Dir | Out-Null
$profile = Join-Path $Dir ("p_" + [guid]::NewGuid().ToString("N"))
$url = "file:///" + ($Dir -replace '\\', '/') + "/" + $Page
$outPath = Join-Path $Dir $Out
$common = @("--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", "--allow-file-access-from-files",
            "--user-data-dir=$profile", "--virtual-time-budget=3000")
if ($Mode -eq "dom") {
  Start-Process -FilePath $edge -ArgumentList ($common + @("--dump-dom", $url)) -Wait -NoNewWindow `
    -RedirectStandardOutput $outPath -RedirectStandardError (Join-Path $Dir "err.txt")
} else {
  Start-Process -FilePath $edge -ArgumentList ($common + @("--window-size=$Width,$Height", "--screenshot=$outPath", $url)) -Wait `
    -RedirectStandardError (Join-Path $Dir "err.txt")
}
Remove-Item -Recurse -Force $profile -ErrorAction SilentlyContinue
"$outPath exists: $(Test-Path $outPath)"
