<#
  Grimfall skin generator: one-time setup on the PC with the GPU.

  Installs, all under C:\Users\<you>\skin_gen (nothing else on the PC is touched):
    ComfyUI (pinned version) in its own Python 3.11 venv, with PyTorch for CUDA 12.8
    FLUX.2 [klein] 4B          fp8, ~11.6 GB with its text encoder and VAE   (Apache 2.0)
    Qwen-Image-Edit-2511       int8 or fp8, ~30 GB with its parts           (Apache 2.0)
    FLUX 3 Image Klein         int8, ~10 GB, only with -Flux3               (FLUX Kommunity licence, gated)

  Run it from the Grimfall folder:   tools\skins\gen\setup.bat
  Options:  -Flux3     also download FLUX 3 Image Klein. First accept its licence while logged in at
                       https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy, and have a
                       Hugging Face access token ready (read access): the script asks for it, or reads HF_TOKEN.
            -SkipQwen  leave out Qwen-Image-Edit (saves ~30 GB)
            -QwenFp8   use Qwen's fp8 build instead of int8
            -Root D:\skin_gen   install somewhere else (then set SKIN_GEN_DIR to the same folder)
  Safe to run again: finished steps and finished downloads are skipped, broken downloads resume.
#>
param(
    [string]$Root = "$env:USERPROFILE\skin_gen",
    [switch]$Flux3,
    [switch]$SkipQwen,
    [switch]$QwenFp8
)

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
$ComfyCommit = '9cdcb79fe64a505628a2d9ed43e91c9316ed3f22'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Say($msg) { Write-Host ""; Write-Host "== $msg" -ForegroundColor Yellow }
function Ok($msg) { Write-Host "   $msg" -ForegroundColor Green }
function Fail($msg) {
    Write-Host ""; Write-Host "STOPPED: $msg" -ForegroundColor Red
    Write-Host "Nothing is lost: fix the problem and run setup again, it picks up where it stopped."
    exit 1
}

# ---------------------------------------------------------------- checks
Say "Checking this PC"
$Python = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
if (-not (Test-Path $Python)) {
    $found = & py -3.11 -c "import sys; print(sys.executable)" 2>$null
    if ($LASTEXITCODE -eq 0 -and $found) { $Python = $found.Trim() } else { Fail "Python 3.11 not found (it was at $Python for the audio tools)." }
}
Ok "Python: $Python"
$smi = & nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader 2>$null
if ($LASTEXITCODE -ne 0) { Fail "nvidia-smi didn't answer: is the NVIDIA driver installed?" }
Ok "GPU: $smi"
$curl = "$env:SystemRoot\System32\curl.exe"
if (-not (Test-Path $curl)) { Fail "curl.exe is missing from Windows\System32" }
New-Item -ItemType Directory -Force -Path $Root | Out-Null
$drive = (Get-Item $Root).PSDrive
$freeGB = [math]::Round($drive.Free / 1GB)
$needGB = 25
if (-not $SkipQwen) { $needGB += 32 }
if ($Flux3) { $needGB += 11 }
Ok "Free space on $($drive.Name): $freeGB GB (this setup needs about $needGB GB)"
if ($freeGB -lt $needGB) { Fail "not enough free space on $($drive.Name):" }

$HfToken = $env:HF_TOKEN
if ($Flux3 -and -not $HfToken) {
    Write-Host ""
    Write-Host "FLUX 3 Image Klein is gated: accept its licence at https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy"
    Write-Host "while logged in, then paste a Hugging Face access token (read access). It isn't saved anywhere."
    $sec = Read-Host "Token" -AsSecureString
    $HfToken = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    if (-not $HfToken) { Fail "no token given (run again without -Flux3 to skip FLUX 3)" }
}

# ---------------------------------------------------------------- ComfyUI
Say "ComfyUI (pinned to $($ComfyCommit.Substring(0,7)))"
$Comfy = Join-Path $Root 'ComfyUI'
$marker = Join-Path $Root 'comfy_commit.txt'
$have = if (Test-Path $marker) { (Get-Content $marker -Raw).Trim() } else { '' }
if ((Test-Path (Join-Path $Comfy 'main.py')) -and $have -eq $ComfyCommit) {
    Ok "already installed"
} else {
    if (Test-Path $Comfy) {
        $old = "$Comfy.old_$(Get-Date -Format yyyyMMddHHmmss)"
        Move-Item $Comfy $old
        Ok "kept the previous ComfyUI as $old (its models stay there: move them back into ComfyUI\models)"
    }
    $zip = Join-Path $Root 'comfyui.zip'
    & $curl -L --fail --retry 5 -o $zip "https://github.com/Comfy-Org/ComfyUI/archive/$ComfyCommit.zip"
    if ($LASTEXITCODE -ne 0) { Fail "couldn't download ComfyUI from GitHub" }
    $tmp = Join-Path $Root '_unzip'
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive -Path $zip -DestinationPath $tmp -Force
    Move-Item (Join-Path $tmp "ComfyUI-$ComfyCommit") $Comfy
    Remove-Item $tmp -Recurse -Force
    Remove-Item $zip -Force
    Set-Content -Path $marker -Value $ComfyCommit
    Ok "installed in $Comfy"
}

# ---------------------------------------------------------------- Python environment
Say "Python environment (its own venv; the audio tools' venvs are left alone)"
$VPy = Join-Path $Root 'venv\Scripts\python.exe'
if (-not (Test-Path $VPy)) {
    & $Python -m venv (Join-Path $Root 'venv')
    if ($LASTEXITCODE -ne 0) { Fail "couldn't make the venv" }
}
& $VPy -m pip install --upgrade pip --quiet
$torchOk = $false
& $VPy -c "import torch" 2>$null
if ($LASTEXITCODE -eq 0) { $torchOk = $true; Ok "PyTorch already installed" }
if (-not $torchOk) {
    Write-Host "   installing PyTorch for CUDA 12.8 (about 3 GB)..."
    & $VPy -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
    if ($LASTEXITCODE -ne 0) { Fail "PyTorch didn't install" }
}
$gpu = (& $VPy (Join-Path $Here 'check_gpu.py')) | Select-Object -Last 1 | ConvertFrom-Json
if (-not $gpu.available) { Fail "PyTorch can't see the GPU (torch $($gpu.torch))" }
if (-not $gpu.arch_ok) {
    Write-Host "   this PyTorch build has no kernels for your card (compute $($gpu.capability)): trying the CUDA 12.6 build"
    & $VPy -m pip install --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu126
    $gpu = (& $VPy (Join-Path $Here 'check_gpu.py')) | Select-Object -Last 1 | ConvertFrom-Json
    if (-not $gpu.arch_ok) { Fail "no PyTorch build here supports compute $($gpu.capability)" }
}
Ok "torch $($gpu.torch) (CUDA $($gpu.cuda)) on $($gpu.device), $($gpu.vram_gb) GB, compute $($gpu.capability); fp16 ok: $($gpu.fp16_ok); int8 ok: $($gpu.int8_ok)"
Write-Host "   installing ComfyUI's requirements..."
& $VPy -m pip install -r (Join-Path $Comfy 'requirements.txt') --quiet
if ($LASTEXITCODE -ne 0) { Fail "ComfyUI's requirements didn't install" }
Ok "ready"

# ---------------------------------------------------------------- models
function Get-Model($Url, $Folder, $Name, [switch]$Gated) {
    $dir = Join-Path $Comfy "models\$Folder"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $dest = Join-Path $dir $Name
    if (Test-Path $dest) { Ok "$Name (already here)"; return }
    Write-Host "   downloading $Name ..."
    $cargs = @('-L', '--fail', '--retry', '5', '--retry-delay', '5', '-C', '-', '-o', "$dest.part")
    if ($HfToken) { $cargs += @('-H', "Authorization: Bearer $HfToken") }
    & $curl @cargs $Url
    if ($LASTEXITCODE -ne 0) {
        if ($Gated) { Fail "$Name was refused: accept the licence on its Hugging Face page while logged in, and check the token." }
        Fail "$Name didn't download (curl error $LASTEXITCODE): run setup again to resume"
    }
    Move-Item "$dest.part" $dest -Force
    Ok "$Name"
}

Say "FLUX.2 [klein] 4B (the bulk renderer)"
Get-Model 'https://huggingface.co/black-forest-labs/FLUX.2-klein-4b-fp8/resolve/main/flux-2-klein-4b-fp8.safetensors' 'diffusion_models' 'flux-2-klein-4b-fp8.safetensors'
Get-Model 'https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors' 'text_encoders' 'qwen_3_4b.safetensors'
Get-Model 'https://huggingface.co/Comfy-Org/flux2-dev/resolve/main/split_files/vae/flux2-vae.safetensors' 'vae' 'flux2-vae.safetensors'

$qwenUnet = ''
if (-not $SkipQwen) {
    Say "Qwen-Image-Edit-2511 (the anchor renderer)"
    if ($QwenFp8 -or -not $gpu.int8_ok) { $qwenUnet = 'qwen_image_edit_2511_fp8mixed.safetensors' } else { $qwenUnet = 'qwen_image_edit_2511_int8_convrot.safetensors' }
    Get-Model "https://huggingface.co/Comfy-Org/Qwen-Image-Edit_ComfyUI/resolve/main/split_files/diffusion_models/$qwenUnet" 'diffusion_models' $qwenUnet
    Get-Model 'https://huggingface.co/Comfy-Org/HunyuanVideo_1.5_repackaged/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors' 'text_encoders' 'qwen_2.5_vl_7b_fp8_scaled.safetensors'
    Get-Model 'https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors' 'vae' 'qwen_image_vae.safetensors'
    Get-Model 'https://huggingface.co/lightx2v/Qwen-Image-Edit-2511-Lightning/resolve/main/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors' 'loras' 'Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors'
}

if ($Flux3) {
    Say "FLUX 3 Image Klein (optional contender)"
    Get-Model 'https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy/resolve/main/diffusion_models/flux3-image-klein-int8-convrot.safetensors' 'diffusion_models' 'flux3-image-klein-int8-convrot.safetensors' -Gated
    Get-Model 'https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy/resolve/main/text_encoders/qwen3vl_4b_int8_convrot.safetensors' 'text_encoders' 'qwen3vl_4b_int8_convrot.safetensors' -Gated
}
$HfToken = $null

# ---------------------------------------------------------------- settings and launcher
$settings = [ordered]@{
    comfy_commit = $ComfyCommit
    qwen_unet = $qwenUnet
    gpu = $gpu.device
    vram_gb = $gpu.vram_gb
    capability = $gpu.capability
    torch = $gpu.torch
    fp16_ok = $gpu.fp16_ok
    int8_ok = $gpu.int8_ok
    set_up = (Get-Date -Format s)
}
$settings | ConvertTo-Json | Set-Content -Path (Join-Path $Root 'skin_gen.json') -Encoding UTF8
@"
@echo off
rem Starts ComfyUI for the skin generator (the trial and Skin Studio start it themselves; this is for looking around).
cd /d "%~dp0ComfyUI"
"%~dp0venv\Scripts\python.exe" main.py --listen 127.0.0.1 --port 8188 --reserve-vram 0.7 --preview-method none
pause
"@ | Set-Content -Path (Join-Path $Root 'start_comfy.bat') -Encoding ASCII

Say "Done"
Write-Host "Everything is in $Root."
Write-Host "Next: run tools\skins\gen\run_trial.bat from the Grimfall folder (about an hour; it opens the report when it's done)."
