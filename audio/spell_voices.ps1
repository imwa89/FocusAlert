$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$voices = [ordered]@{ male='Microsoft Pavel'; female='Microsoft Irina Desktop' }
$plan = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'spell_voices.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($key in $voices.Keys) {
  if (-not ($plan | Where-Object { $_.voice -eq $key } | Select-Object -First 1)) { continue }
  $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    $synth.SelectVoice($voices[$key])
    $synth.Rate=1
    $synth.Volume=100
    foreach ($entry in $plan) {
      if ($entry.voice -ne $key) { continue }
      if ($entry.id -notmatch '^[a-z_]+$') { throw 'Unexpected audio event id' }
      $dest=Join-Path $PSScriptRoot ("record_" + $entry.id + ".wav")
      $synth.SetOutputToWaveFile($dest)
      $synth.Speak($entry.text + ".")
      $synth.SetOutputToNull()
    }
  } finally { $synth.Dispose() }
}
