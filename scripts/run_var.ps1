# Одна итерация расчёта для любого варианта:
# run_var.ps1 -Root D:\work\var18 -Model model.prt -Dir it1 -Thick "44:3 74:3 ..." -Name S-32_Ivanov_v18 -Who Ivanov -R 9000 -Skin 44,74,154,67,71,18 -Mat D19,71000,0.33,2760 -Size 12 -SigmaT 340 [-Offset]
param([string]$Root, [string]$Model, [string]$Dir, [string]$Thick, [string]$Name, [string]$Who, [double]$R, [string]$Skin,
      [string]$Mat, [string]$Size = '10', [double]$SigmaT = 320, [switch]$Offset, [switch]$Err, [string]$ZSize = '', [string]$EType = 'CTRIA3',
      [double]$Dp = 0.053, [string]$NxBin = 'C:\Program Files\Siemens\NX 12.0\NXBIN', [string]$Scratch = '')
if ($Scratch) { $env:TEMP = $env:TMP = $Scratch }   # временные файлы Nastran (до сотен ГБ) — на диск с местом
$fem = $PSScriptRoot; $d = "$Root\$Dir"
if (Test-Path $d) { throw "folder $d already exists" }
New-Item -ItemType Directory $d | Out-Null
Copy-Item "$Root\$Model" "$d\$Name.prt"
Set-Location $fem
$a = @("$d\$Name.prt", "$d\${Name}_fem1.fem", $Dir) + $Thick.Split(' ') + @("who=$Who", "skin=$Skin", "mat=$Mat", "size=$Size", "etype=$EType") + $(if ($ZSize) {"zsize=$ZSize"})
if ($Offset) { $a += 'offset' }
& "$NxBin\run_journal.exe" build_fem.py -args @a | Select -Last 1
& "$NxBin\run_journal.exe" build_sim.py -args "$d\${Name}_fem1.fem" "$d\${Name}_sim1.sim" $Dp $Skin solve "R=$R" 'strain' $(if ($Err) {'err'}) $(if ($EType -eq 'CTRIA6') {'p4'}) | Select -Last 1
Start-Sleep 10
$t0 = Get-Date
while (((Get-Date) - $t0).TotalSeconds -lt 7200 -and -not (Select-String -Path "$d\*.f06" -Pattern 'END OF JOB' -Quiet -ErrorAction SilentlyContinue)) { Start-Sleep 10 }
Start-Sleep 5
$env:PYTHONIOENCODING = 'utf-8'; $env:SIGMA_T = "$SigmaT"
$res = Get-ChildItem $d -Filter '*-solution_1.op2' | Select -First 1
python "$fem\results.py" ($res.FullName -replace '\.op2$', '') | Out-File "$d\results.txt" -Encoding utf8
Get-Content "$d\results.txt" -Encoding utf8
