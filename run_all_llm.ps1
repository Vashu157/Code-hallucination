# LLM detectors on the 150-item gold set. Keys come from .env (gitignored):
#   GOOGLE_API_KEY or GEMINI_API_KEY  (default provider)   |   GROQ_API_KEY (LLM_PROVIDER=groq)
# Every response is cached in cache\llm\, so if the free-tier daily quota runs out (or the run is
# interrupted) just re-launch: finished samples are skipped and cached calls cost nothing.
# Usage: run_all_llm.ps1 [-Detectors dyn_llm] [-Tag dyn]
param([string]$Detectors = "dyn_llm,selfcheck,sac3", [string]$Tag = "all")
Set-Location $PSScriptRoot
if (-not $env:LLM_PROVIDER) { $env:LLM_PROVIDER = "gemini" }
if (-not $env:LLM_MODEL)    { $env:LLM_MODEL = "gemini-3.5-flash-lite" }
if (-not $env:LLM_RPM)      { $env:LLM_RPM = "12" }
$env:PYTHONUNBUFFERED = "1"
python run_study.py run --detectors $Detectors --set gold *>> "results\study\run_llm_$Tag.log"
"done $(Get-Date -Format o) exit=$LASTEXITCODE" | Out-File "results\study\LLM_DONE_$Tag.txt"
