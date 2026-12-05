param(
    [Parameter(ParameterSetName = 'Generate', Mandatory = $true)]
    [string]$Text,

    [Parameter(ParameterSetName = 'Generate', Mandatory = $true)]
    [string]$Output,

    [Parameter(ParameterSetName = 'Generate')]
    [string]$VoiceId = 's3HcihgjJqNMQfwYBKLg',

    [Parameter(ParameterSetName = 'Generate')]
    [string]$ModelId = 'eleven_v3',

    [Parameter(ParameterSetName = 'Generate')]
    [ValidateSet(0.0, 0.5, 1.0)]
    [double]$Stability = 0.5,

    [Parameter(ParameterSetName = 'Generate')]
    [ValidateRange(0.0, 1.0)]
    [double]$SimilarityBoost = 0.8,

    [Parameter(ParameterSetName = 'Generate')]
    [ValidateRange(0.7, 1.2)]
    [double]$Speed = 1.0,

    [Parameter(ParameterSetName = 'ListVoices', Mandatory = $true)]
    [switch]$ListVoices
)

$ErrorActionPreference = 'Stop'
$secretPath = Join-Path $env:USERPROFILE '.codex\secrets\elevenlabs_api_key.dpapi'

if (-not (Test-Path -LiteralPath $secretPath)) {
    throw "Chave protegida do ElevenLabs não encontrada em $secretPath"
}

$protectedKey = (Get-Content -Raw -LiteralPath $secretPath).Trim()
$secureKey = ConvertTo-SecureString -String $protectedKey
$keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)

try {
    $apiKey = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer)
    $headers = @{ 'xi-api-key' = $apiKey }

    if ($ListVoices) {
        $response = Invoke-RestMethod `
            -Uri 'https://api.elevenlabs.io/v2/voices?page_size=100&include_total_count=false' `
            -Headers $headers `
            -Method Get

        $response.voices |
            Select-Object name, voice_id, category, description |
            ConvertTo-Json -Depth 4
        exit 0
    }

    $outputPath = [IO.Path]::GetFullPath($Output)
    $outputDirectory = [IO.Path]::GetDirectoryName($outputPath)
    if (-not (Test-Path -LiteralPath $outputDirectory)) {
        New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
    }

    $body = @{
        text = $Text
        model_id = $ModelId
        voice_settings = @{
            stability = $Stability
            similarity_boost = $SimilarityBoost
            style = 0.15
            use_speaker_boost = $true
            speed = $Speed
        }
    } | ConvertTo-Json -Depth 4

    $uri = "https://api.elevenlabs.io/v1/text-to-speech/$VoiceId`?output_format=mp3_44100_128"
    Invoke-WebRequest `
        -Uri $uri `
        -Headers $headers `
        -Method Post `
        -ContentType 'application/json; charset=utf-8' `
        -Body $body `
        -OutFile $outputPath | Out-Null

    Write-Output $outputPath
}
finally {
    if ($keyPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer)
    }
    $apiKey = $null
}
