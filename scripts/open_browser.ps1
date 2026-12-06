param(
  [ValidateRange(1, 65535)]
  [int]$Port = 9223,
  [string]$BrowserPath = "",
  [string]$ProfileDir = "",
  [string]$ConfigPath = "",
  [string]$SellerSpriteUrl = "https://www.sellersprite.com/",
  [string]$AmazonUrl = "https://www.amazon.com/"
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "browser_runtime.ps1")

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$StateDir = Join-Path $ProjectRoot ".workflow-state"
if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
  $ConfigPath = Join-Path $StateDir "browser.json"
}

if (Test-Path -LiteralPath $ConfigPath) {
  $saved = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 |
    ConvertFrom-Json
  if (
    [string]::IsNullOrWhiteSpace($ProfileDir) -and
    -not [string]::IsNullOrWhiteSpace([string]$saved.profile_dir)
  ) {
    $ProfileDir = [string]$saved.profile_dir
  }
  if (
    [string]::IsNullOrWhiteSpace($BrowserPath) -and
    -not [string]::IsNullOrWhiteSpace([string]$saved.browser_path)
  ) {
    $BrowserPath = [string]$saved.browser_path
  }
}

if ([string]::IsNullOrWhiteSpace($ProfileDir)) {
  $ProfileDir = Join-Path $StateDir "browser-profile"
}
$ProfileDir = [System.IO.Path]::GetFullPath($ProfileDir).TrimEnd('\')
$ConfigPath = [System.IO.Path]::GetFullPath($ConfigPath)

function Resolve-BrowserPath {
  param([string]$ExplicitPath)

  if (-not [string]::IsNullOrWhiteSpace($ExplicitPath)) {
    if (Test-Path -LiteralPath $ExplicitPath) {
      return (Resolve-Path -LiteralPath $ExplicitPath).Path
    }
    throw "Browser does not exist: $ExplicitPath"
  }

  $candidates = @(
    (Join-Path $env:ProgramFiles "Google\Chrome\Application\chrome.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Google\Chrome\Application\chrome.exe"),
    (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe"),
    (Join-Path $env:LOCALAPPDATA "Microsoft\Edge\Application\msedge.exe"),
    (Join-Path $env:ProgramFiles "Microsoft\Edge\Application\msedge.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Microsoft\Edge\Application\msedge.exe")
  ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

  foreach ($candidate in $candidates) {
    if (Test-Path -LiteralPath $candidate) {
      return (Resolve-Path -LiteralPath $candidate).Path
    }
  }
  throw "Google Chrome or Microsoft Edge was not found."
}

$Browser = Resolve-BrowserPath -ExplicitPath $BrowserPath
$runningPort = Get-RunningProjectBrowserPort $ProfileDir
if ($runningPort) {
  Save-ProjectBrowserConfig $ConfigPath $ProfileDir $Browser $runningPort
  Write-Host "[reuse] Project browser is running: http://127.0.0.1:$runningPort"
  Write-Host "Profile directory: $ProfileDir"
  exit 0
}

if (@(Get-ProjectBrowserProcesses $ProfileDir).Count -gt 0) {
  throw "The project profile has a browser process without CDP. Close that window and retry: $ProfileDir"
}

$preferredPort = $Port
$Port = Find-FreeBrowserPort $preferredPort
if ($Port -ne $preferredPort) {
  Write-Host "[port] $preferredPort is occupied; using $Port."
}

New-Item -ItemType Directory -Force -Path $ProfileDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $ConfigPath) |
  Out-Null

Start-Process -FilePath $Browser -ArgumentList @(
  "--remote-debugging-address=127.0.0.1",
  "--remote-debugging-port=$Port",
  "--user-data-dir=`"$ProfileDir`"",
  "--no-first-run",
  "--no-default-browser-check",
  "--new-window",
  $SellerSpriteUrl,
  $AmazonUrl
) | Out-Null

$deadline = (Get-Date).AddSeconds(20)
do {
  if (Test-ProjectDevToolsEndpoint $Port $ProfileDir) {
    Save-ProjectBrowserConfig $ConfigPath $ProfileDir $Browser $Port
    Write-Host "[ready] Project browser is open."
    Write-Host "Browser: $Browser"
    Write-Host "CDP URL: http://127.0.0.1:$Port"
    Write-Host "Profile directory: $ProfileDir"
    Write-Host "Runtime config: $ConfigPath"
    exit 0
  }
  Start-Sleep -Milliseconds 500
} while ((Get-Date) -lt $deadline)

throw "The browser did not expose CDP for this project profile within 20 seconds."
