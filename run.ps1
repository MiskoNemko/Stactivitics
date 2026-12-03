$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Najprv vytvorte .venv a nainstalujte requirements.txt' }
& $python -m streamlit run (Join-Path $PSScriptRoot 'app.py') --server.address 127.0.0.1
