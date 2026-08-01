$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

python scripts\run_pipeline.py
