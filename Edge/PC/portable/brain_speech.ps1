Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice("Microsoft Huihui Desktop")
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)
$i=0
foreach ($sentence in @("暂停","只观察","取消任务","把红色物体抓起来，向右移动十厘米","停止动作","拿起来保持不动")){
 $voice.SetOutputToWaveFile((Join-Path (Get-Location) "results/brain3/s$i.wav"),$format)
 $voice.Speak($sentence)
 $voice.SetOutputToNull()
 $i++
}
$voice.Dispose()
