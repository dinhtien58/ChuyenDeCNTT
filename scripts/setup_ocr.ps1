[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$WorkspaceRoot,
    [string]$SevenZipPath
)

$ErrorActionPreference = 'Stop'
if (-not $WorkspaceRoot) { $WorkspaceRoot = Split-Path -Parent $PSScriptRoot }
$workspacePath = [System.IO.Path]::GetFullPath($WorkspaceRoot)
$downloadRoot = Join-Path $workspacePath 'tmp\tools'
$ocrRoot = Join-Path $workspacePath '.tools\tesseract'
$tessdataRoot = Join-Path $ocrRoot 'tessdata'

if ($SevenZipPath) {
    $sevenZipCmd = (Resolve-Path -LiteralPath $SevenZipPath).Path
} else {
    $sevenZipCandidates = @(
        (Join-Path ${env:ProgramFiles} '7-Zip\7z.exe'),
        (Join-Path ${env:ProgramFiles(x86)} '7-Zip\7z.exe')
    )
    $sevenZipFromPath = Get-Command '7z.exe' -ErrorAction SilentlyContinue
    if ($sevenZipFromPath) { $sevenZipCandidates += $sevenZipFromPath.Source }
    $sevenZipCmd = $sevenZipCandidates |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
    if (-not $sevenZipCmd) {
        throw 'Khong tim thay 7z.exe. Cai 7-Zip hoac truyen -SevenZipPath <duong-dan-7z.exe>.'
    }
}

$installerName = 'tesseract-ocr-w64-setup-5.5.3.20260724.exe'
$installerUrl = 'https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/' + $installerName
$installerHash = 'BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4'
$binaryHash = 'C66F0F12ED76F6AA455DAC97684BBC86756D6A732380BEE09122454CFDA3F420'
$models = @(
    @{
        Name = 'eng.traineddata'
        Url = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/eng.traineddata'
        Hash = '7D4322BD2A7749724879683FC3912CB542F19906C83BCC1A52132556427170B2'
    },
    @{
        Name = 'vie.traineddata'
        Url = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/vie.traineddata'
        Hash = '79DF64CAF7BCFB2A27DF5042ECB6121E196EADA34DA774956995747636D5BFA1'
    }
)

function Test-ExpectedHash {
    param([string]$Path, [string]$ExpectedHash)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -eq $ExpectedHash
}

function Get-VerifiedDownload {
    param([string]$Url, [string]$Path, [string]$ExpectedHash)
    if (Test-ExpectedHash -Path $Path -ExpectedHash $ExpectedHash) { return }
    # Downloads are staged locally; never execute the downloaded installer.
    Invoke-WebRequest -Uri $Url -OutFile $Path -UseBasicParsing
    if (-not (Test-ExpectedHash -Path $Path -ExpectedHash $ExpectedHash)) {
        throw "SHA256 khong khop: $Path. Da dung, khong su dung tep vua tai."
    }
}

if (-not $PSCmdlet.ShouldProcess($ocrRoot, 'Chuan bi OCR portable tu official release, kiem SHA256 va giai nen bang 7-Zip')) {
    Write-Output "7-Zip: $sevenZipCmd"
    Write-Output "Installer: $installerUrl"
    Write-Output "OCR destination: $ocrRoot"
    Write-Output 'Khong cai he thong, khong sua PATH, khong xoa thu muc.'
    return
}

New-Item -ItemType Directory -Path $downloadRoot, $ocrRoot, $tessdataRoot -Force | Out-Null
$installerPath = Join-Path $downloadRoot $installerName
Get-VerifiedDownload -Url $installerUrl -Path $installerPath -ExpectedHash $installerHash

$binaryPath = Join-Path $ocrRoot 'tesseract.exe'
if (-not (Test-ExpectedHash -Path $binaryPath -ExpectedHash $binaryHash)) {
    & $sevenZipCmd 'x' $installerPath "-o$ocrRoot" '-y'
    if ($LASTEXITCODE -ne 0) { throw "7-Zip that bai: exit $LASTEXITCODE" }
}
if (-not (Test-ExpectedHash -Path $binaryPath -ExpectedHash $binaryHash)) {
    throw 'SHA256 tesseract.exe sau giai nen khong khop.'
}

foreach ($model in $models) {
    $targetPath = Join-Path $tessdataRoot $model.Name
    if (-not (Test-ExpectedHash -Path $targetPath -ExpectedHash $model.Hash)) {
        $stagedPath = Join-Path $downloadRoot $model.Name
        Get-VerifiedDownload -Url $model.Url -Path $stagedPath -ExpectedHash $model.Hash
        Copy-Item -LiteralPath $stagedPath -Destination $targetPath -Force
    }
    if (-not (Test-ExpectedHash -Path $targetPath -ExpectedHash $model.Hash)) {
        throw "SHA256 language model khong khop: $targetPath"
    }
}

& $binaryPath '--version'
if ($LASTEXITCODE -ne 0) { throw "Tesseract khong chay duoc: exit $LASTEXITCODE" }
$languageOutput = & $binaryPath '--tessdata-dir' $tessdataRoot '--list-langs'
if ($LASTEXITCODE -ne 0) { throw 'Khong doc duoc danh sach ngon ngu OCR.' }
Write-Output $languageOutput
foreach ($requiredLanguage in @('eng', 'vie')) {
    if (-not ($languageOutput | Where-Object { $_.Trim() -eq $requiredLanguage })) {
        throw "Thieu language model: $requiredLanguage"
    }
}
Write-Output "OCR san sang: $binaryPath"
Write-Output 'Ung dung tu nhan .tools/tesseract/tesseract.exe; khong can sua PATH.'
