param(
    [Parameter(Mandatory = $true)]
    [string]$TakesRoot,

    [Parameter(Mandatory = $true)]
    [string]$Timeline,

    [Parameter(Mandatory = $true)]
    [string]$Narration,

    [Parameter(Mandatory = $true)]
    [string]$Captions,

    [Parameter(Mandatory = $true)]
    [string]$Output,

    [string]$WorkDir,
    [string]$Ffmpeg
)

$ErrorActionPreference = 'Stop'

function Format-FilterNumber([double]$Value) {
    return $Value.ToString('0.###', [Globalization.CultureInfo]::InvariantCulture)
}

if (-not $Ffmpeg) {
    $ffmpegCommand = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($ffmpegCommand) {
        $Ffmpeg = $ffmpegCommand.Source
    }
    else {
        $Ffmpeg = Join-Path $env:LOCALAPPDATA 'Temp\codex_video_deps\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe'
    }
}

foreach ($required in @($Ffmpeg, $TakesRoot, $Timeline, $Narration, $Captions)) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Entrada obrigatória não encontrada: $required"
    }
}

if (-not $WorkDir) {
    $WorkDir = Join-Path $env:LOCALAPPDATA ('Temp\codex_criativo_' + [guid]::NewGuid().ToString('N'))
}
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

$config = Get-Content -Raw -LiteralPath $Timeline | ConvertFrom-Json
if (-not $config.segments -or $config.segments.Count -eq 0) {
    throw 'A timeline não contém segmentos.'
}

$duplicatePaths = $config.segments |
    Group-Object { $_.path.ToString().ToLowerInvariant() } |
    Where-Object Count -gt 1
if ($duplicatePaths -and -not $config.allow_repeats) {
    throw "A timeline repete takes: $($duplicatePaths.Name -join ', ')"
}

$narrationPcm = Join-Path $WorkDir 'narracao_pcm.wav'
$silentVideo = Join-Path $WorkDir 'video_sem_audio.mp4'
$temporaryOutput = Join-Path $WorkDir 'resultado.mp4'
$captionCopy = Join-Path $WorkDir 'legendas.ass'
$fontDir = Join-Path $WorkDir 'fonts'

Copy-Item -LiteralPath $Captions -Destination $captionCopy -Force
New-Item -ItemType Directory -Force -Path $fontDir | Out-Null
$impactFont = Join-Path $env:WINDIR 'Fonts\impact.ttf'
if (Test-Path -LiteralPath $impactFont) {
    Copy-Item -LiteralPath $impactFont -Destination (Join-Path $fontDir 'impact.ttf') -Force
}

& $Ffmpeg -hide_banner -loglevel error -y `
    -i $Narration -map 0:a:0 -c:a pcm_s16le -ar 44100 -ac 2 $narrationPcm
if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar a narração PCM.' }

$tonemap = 'zscale=t=linear:npl=100,format=gbrpf32le,tonemap=hable:desat=0,zscale=p=bt709:t=bt709:m=bt709:r=tv,format=yuv420p'
$fit = 'scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30'
$clipPaths = @()

for ($i = 0; $i -lt $config.segments.Count; $i++) {
    $segment = $config.segments[$i]
    if ([double]$segment.duration -le 0 -or [double]$segment.start -lt 0) {
        throw "Tempo inválido no segmento $($i + 1)."
    }

    $inputPath = Join-Path $TakesRoot $segment.path
    if (-not (Test-Path -LiteralPath $inputPath)) {
        throw "Take não encontrado no segmento $($i + 1): $inputPath"
    }

    $clipPath = Join-Path $WorkDir ('clip_{0:00}.mp4' -f ($i + 1))
    $videoFilter = if ($segment.hdr) { "$tonemap,$fit" } else { "$fit,format=yuv420p" }

    & $Ffmpeg -hide_banner -loglevel error -y `
        -ss ([double]$segment.start) -i $inputPath -t ([double]$segment.duration) -an `
        -vf $videoFilter -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p `
        -profile:v high -level 4.1 -g 60 -keyint_min 30 -movflags +faststart $clipPath
    if ($LASTEXITCODE -ne 0) { throw "Falha ao renderizar o segmento $($i + 1)." }
    $clipPaths += $clipPath
}

$concatList = Join-Path $WorkDir 'concat.txt'
# UTF-8 sem BOM: o Set-Content -Encoding utf8 do PowerShell 5.1 grava BOM e o
# demuxer concat do ffmpeg rejeita o arquivo ("Invalid data found").
$concatLines = $clipPaths | ForEach-Object { "file '$($_ -replace "'", "''")'" }
[IO.File]::WriteAllLines($concatList, [string[]]$concatLines, (New-Object Text.UTF8Encoding $false))

& $Ffmpeg -hide_banner -loglevel error -y `
    -f concat -safe 0 -i $concatList -c copy $silentVideo
if ($LASTEXITCODE -ne 0) { throw 'Falha ao concatenar os takes.' }

$transitionParts = @()
if ($null -ne $config.transition_times) {
    foreach ($time in @($config.transition_times)) {
        $start = [math]::Max(0, [double]$time - 0.10)
        $end = [double]$time + 0.10
        $transitionParts += "between(t,$(Format-FilterNumber $start),$(Format-FilterNumber $end))"
    }
}
$transitionFilter = if ($transitionParts.Count -gt 0) {
    "gblur=sigma=10:enable='$($transitionParts -join '+')',"
}
else { '' }

$fadeStart = if ($null -ne $config.fade_start) { [double]$config.fade_start } else { 99999 }
$fadeDuration = if ($null -ne $config.fade_duration) { [double]$config.fade_duration } else { 0.4 }
$videoFilter = "tpad=stop_mode=clone:stop_duration=2.0,$transitionFilter" +
    "subtitles='legendas.ass':fontsdir='fonts',fade=t=out:st=$(Format-FilterNumber $fadeStart):d=$(Format-FilterNumber $fadeDuration)"
$audioFilter = '[1:a]highpass=f=75,lowpass=f=15500,volume=1.08,aformat=channel_layouts=stereo,alimiter=limit=0.90[aout]'

Push-Location $WorkDir
try {
    & $Ffmpeg -hide_banner -loglevel fatal -y `
        -i $silentVideo -i $narrationPcm `
        -filter_complex "$audioFilter;[0:v]$videoFilter[vout]" `
        -map '[vout]' -map '[aout]' -c:v libx264 -preset medium -crf 17 `
        -pix_fmt yuv420p -profile:v high -level 4.1 -c:a aac -b:a 192k -ar 44100 `
        -movflags +faststart -shortest $temporaryOutput
}
finally {
    Pop-Location
}

if ($LASTEXITCODE -ne 0) { throw 'Falha na renderização final.' }
$outputPath = [IO.Path]::GetFullPath($Output)
$outputDirectory = [IO.Path]::GetDirectoryName($outputPath)
if (-not (Test-Path -LiteralPath $outputDirectory)) {
    New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
}
Copy-Item -LiteralPath $temporaryOutput -Destination $outputPath -Force
Write-Output $outputPath
