[CmdletBinding()]
param(
 [ValidateSet('Check','Find','Prepare','Render')] [string]$Action='Check',
 [string]$Directory, [string]$Search='', [int]$Number=0,
 [string]$Clip, [string]$Second, [string]$Work,
 [ValidateSet(720,1080,2160)][int]$Height=1080,
 [ValidateSet('25','29.97','50','59.94','23.976')][string]$Rate='29.97',
 [ValidateRange(2,30000)][int]$Frames=30
)
$ErrorActionPreference='Stop'
$skill=Split-Path $PSScriptRoot
if($Action -ne 'Check'){
 $rows=Import-Csv -LiteralPath (Join-Path $skill 'assets/presets.csv') -Encoding UTF8
 if($Action -eq 'Find'){
  $rows | Where-Object {(!$Number -or $_.Number -eq "$Number") -and ("$($_.Kind) $($_.Effect) $($_.Preset)").Contains($Search)} |
   Select-Object Number,Kind,Effect,Preset,Difference,Note,@{n='Image';e={Join-Path $skill "assets/$($_.Sheet)"}}
  return
 }
}
function Skip-Vegas($why){[pscustomobject]@{Status='Fallback';Reason=$why}}
if([Environment]::OSVersion.Platform -ne 'Win32NT'){Skip-Vegas 'Windows only';return}
if(!$Directory){$Directory=Join-Path $env:ProgramFiles 'VEGAS\VEGAS Pro 23.0'}
$exe=Join-Path $Directory 'vegas230.exe'
if(!(Test-Path -LiteralPath $exe -PathType Leaf) -or !(Test-Path -LiteralPath (Join-Path $Directory 'ScriptPortal.Vegas.dll') -PathType Leaf)){
 Skip-Vegas 'VEGAS Pro 23 or scripting DLL unavailable';return
}
if(Get-Process -Name vegas230 -ErrorAction SilentlyContinue){Skip-Vegas 'Existing session';return}
if($Action -eq 'Check'){[pscustomobject]@{Status='Detected';Exe=$exe;Build=(Get-Item -LiteralPath $exe).VersionInfo.FileVersion};return}
$row=@($rows | Where-Object Number -eq "$Number")
if($row.Count -ne 1){throw 'Select exactly one catalog number from 1 to 977'}
$r=$row[0]
if(!$Work -or !$Clip -or ($r.Kind -eq 'Transition' -and !$Second)){throw 'Work, Clip and (for transitions) Second are required'}
$folder=(Resolve-Path -LiteralPath $Work).ProviderPath
if(!(Test-Path -LiteralPath $folder -PathType Container)){throw 'Choose an existing work folder'}
function Local-Clip([string]$file){
 $item=Get-Item -LiteralPath $file
 if($item.PSIsContainer -or $item.Extension -ne '.mp4' -or $item.FullName.StartsWith('\\')){throw 'Use local MP4 intermediates'}
 $item.FullName
}
$src=Local-Clip $Clip
$src2=if($r.Kind -eq 'Transition'){Local-Clip $Second}else{''}
$job=Join-Path $folder ('vegas-'+$Number+'-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $job
$utf=[Text.UTF8Encoding]::new($true)
[IO.File]::WriteAllLines((Join-Path $job 'job.txt'),[string[]]@($r.Kind,$r.Plugin,$r.Index,$r.Preset,$Height,$Rate,$Frames,$src,$src2),$utf)
$file=Join-Path $job 'Apply.cs'
$code=[IO.File]::ReadAllText((Join-Path $PSScriptRoot 'Apply.cs.template')).Replace('@@ROOT@@',$job.Replace('"','""'))
[IO.File]::WriteAllText($file,$code,$utf)
if($Action -eq 'Prepare'){[pscustomobject]@{Status='Prepared';Job=$job};return}
$p=Start-Process -WindowStyle Hidden -FilePath $exe -ArgumentList '/SCRIPT',('"'+$file+'"') -PassThru
$log=Join-Path $job 'status.txt'
$limit=[DateTime]::UtcNow.AddMinutes(5)
while(!$p.WaitForExit(1000) -and [DateTime]::UtcNow -lt $limit){
 if(Test-Path -LiteralPath $log){break}
}
$status=if(Test-Path -LiteralPath $log){[IO.File]::ReadAllText($log)}else{'Unconfirmed'}
[pscustomobject]@{Status=$status;Job=$job;PID=$p.Id;Exited=$p.HasExited}
