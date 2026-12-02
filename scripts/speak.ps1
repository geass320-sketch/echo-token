<#
.SYNOPSIS
Read a reviewed UTF-8 podcast script into a local WAV using Windows voices.
.DESCRIPTION
Requires Windows PowerShell 5.1 and an installed System.Speech voice.
This script makes no network calls and never schedules itself.
It is an optional integration; tests in a Linux environment cannot verify voices.
.EXAMPLE
powershell -NoProfile -File .\scripts\speak.ps1 -TextPath .\reports\podcast.md -OutPath .\reports\podcast.wav
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$TextPath,
    [Parameter(Mandatory = $true)][string]$OutPath,
    [string]$Voice,
    [ValidateRange(-10, 10)][int]$Rate = -1,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') {
    throw 'This helper requires Windows and an installed System.Speech voice.'
}
if (-not (Test-Path -LiteralPath $TextPath -PathType Leaf)) {
    throw 'The selected script file does not exist.'
}
$inputPath = (Resolve-Path -LiteralPath $TextPath).Path
$outputPath = [System.IO.Path]::GetFullPath($OutPath)
if ([System.String]::Equals($inputPath, $outputPath, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a WAV destination different from the source text file.'
}
if ([System.IO.Path]::GetExtension($outputPath) -ne '.wav') {
    throw 'OutPath must use the .wav extension.'
}
if ((Test-Path -LiteralPath $outputPath) -and -not $Force) {
    throw 'The destination already exists. Choose another path or pass -Force.'
}
$text = [System.IO.File]::ReadAllText($inputPath, [System.Text.Encoding]::UTF8)
if ([string]::IsNullOrWhiteSpace($text)) {
    throw 'The script is empty.'
}
# Read Markdown as plain speech, never SSML, commands or executable content.
$text = [regex]::Replace($text, '(?m)^#{1,6}\s+', '')
$text = [regex]::Replace($text, '\[([^\]]+)\]\([^)]*\)', '$1')
$text = $text.Replace('**', '').Replace('`', '')
$parentPath = [System.IO.Path]::GetDirectoryName($outputPath)
[System.IO.Directory]::CreateDirectory($parentPath) | Out-Null
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    if ($Voice) {
        $speaker.SelectVoice($Voice)
    }
    $speaker.Rate = $Rate
    $speaker.SetOutputToWaveFile($outputPath)
    $speaker.Speak($text)
    $speaker.SetOutputToNull()
} finally {
    $speaker.Dispose()
}
Write-Output $outputPath
