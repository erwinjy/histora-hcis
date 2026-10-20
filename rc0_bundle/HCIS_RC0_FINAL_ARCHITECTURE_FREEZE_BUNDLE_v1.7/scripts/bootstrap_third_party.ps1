param(
  [string]$Root = "$PSScriptRoot\..\third_party\src",
  [switch]$Update
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Root | Out-Null
$LockPath = Join-Path $PSScriptRoot "..\third_party\third_party.lock.resolved.json"

function Clone-Commit($Name,$Repo,$Commit) {
  $dest=Join-Path $Root $Name
  if (!(Test-Path (Join-Path $dest ".git"))) { git clone $Repo $dest }
  Push-Location $dest
  git fetch --all --tags
  git checkout --detach $Commit
  $sha=(git rev-parse HEAD).Trim()
  Pop-Location
  return $sha
}

$resolved=[ordered]@{}
$resolved.mineru=Clone-Commit "MinerU" "https://github.com/opendatalab/MinerU.git" "22f5abb"
$resolved.paddleocr=Clone-Commit "PaddleOCR" "https://github.com/PaddlePaddle/PaddleOCR.git" "b03f464"
$resolved.mapreader=Clone-Commit "MapReader" "https://github.com/maps-as-data/MapReader.git" "2a7993a"

$existingTres=$null
if ((Test-Path $LockPath) -and (-not $Update)) {
  try {
    $old=Get-Content $LockPath -Raw | ConvertFrom-Json
    $existingTres=$old.t_res
  } catch {}
}

$tdest=Join-Path $Root "T-Res"
if (!(Test-Path (Join-Path $tdest ".git"))) {
  git clone "https://github.com/Living-with-machines/T-Res.git" $tdest
}
Push-Location $tdest
git fetch --all
if ($existingTres) {
  git checkout --detach $existingTres
  $tsha=$existingTres
} else {
  git fetch origin dev
  $tsha=(git rev-parse origin/dev).Trim()
  git checkout --detach $tsha
}
Pop-Location

$resolved.t_res=$tsha
$resolved.deezymatch="PyPI DeezyMatch==1.3.4"
$resolved.networkx="PyPI networkx==3.6.1"
$resolved | ConvertTo-Json | Set-Content -Encoding UTF8 $LockPath

Write-Host "Pinned sources ready: $LockPath"
Write-Host "Run health/resource checks. Code checkout does not imply resource readiness."
