# Long-running, resumable LLM-free pipeline. Safe to re-launch: every step skips finished work.
#   Start-Process powershell -ArgumentList '-File','run_all_llmfree.ps1' -WindowStyle Hidden
Set-Location $PSScriptRoot
python reverify_oracle.py --workers 5 *> results\study\reverify.log
python build_gold_labels.py *> results\study\gold.log
python run_study.py run --detectors static,dyn_visible,dyn_mut,dyn_mut_b --set all --workers 5 *> results\study\run_llmfree.log
python taxonomy_labeler_v2.py *> results\study\labeler.log
"done $(Get-Date -Format o)" | Out-File results\study\LLMFREE_DONE.txt
