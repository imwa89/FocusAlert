$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$phrases = [ordered]@{
  team='союзника'
  warrior='воина'
  paladin='храмовника'
  stalker='разведчика'
  priest='жреца'
  druid='язычника'
  mage='мага'
  necromancer='некроманта'
  psionic='мистика'
  bard='барда'
  engineer='инженера'
  warlock='демонолога'
}
$voices = [ordered]@{ male='Microsoft Pavel'; female='Microsoft Irina Desktop' }
foreach ($key in $voices.Keys) {
  $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    $synth.SelectVoice($voices[$key])
    $synth.Rate=2
    $synth.Volume=100
    foreach ($id in $phrases.Keys) {
      $dest=Join-Path $PSScriptRoot ("record_" + $key + "_" + $id + ".wav")
      $synth.SetOutputToWaveFile($dest)
      $synth.Speak("Прикрой " + $phrases[$id] + ".")
      $synth.SetOutputToNull()
    }
  } finally { $synth.Dispose() }
}
