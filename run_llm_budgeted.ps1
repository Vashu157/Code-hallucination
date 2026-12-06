# Starts run_llm_budgeted.py detached from this terminal.
# Progress:  python run_llm_budgeted.py --status [--provider ollama --model qwen2.5-coder:7b]
# Log:       results\study\run_llm_<model>.log
# Default: gemini-3.5-flash-lite. Gemma 4 31B:  .\run_llm_budgeted.ps1 -Model gemma-4-31b-it -Rpm 25 -Rpd 13500
# Local, no limits, 150 gold items only:
#   .\run_llm_budgeted.ps1 -Provider ollama -Model qwen2.5-coder:7b -Rpm 0 -Rpd 0 -GoldOnly
param([double]$Rpm = 10, [int]$Rpd = 0, [string]$Model = "gemini-3.5-flash-lite", [string]$Provider = "gemini",
      [switch]$BaselinesOnPool, [switch]$GoldOnly)
$root = $PSScriptRoot
$extra = "--rpm $Rpm --rpd $Rpd --model $Model --provider $Provider"
if ($BaselinesOnPool) { $extra += " --baselines-on-pool" }
if ($GoldOnly) { $extra += " --gold-only" }
$log = "results\study\run_llm_" + ($Model -replace '[^A-Za-z0-9.-]+', '-') + ".log"
$cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"Set-Location '$root'; `$env:PYTHONUNBUFFERED='1'; python run_llm_budgeted.py $extra *>> $log`""
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine = $cmd; CurrentDirectory = $root}
if ($r.ReturnValue -eq 0) { "started (pid $($r.ProcessId)); log: $log" } else { "failed to start: $($r.ReturnValue)" }
