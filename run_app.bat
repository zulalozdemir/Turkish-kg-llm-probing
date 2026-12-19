@echo off
cd /d "%~dp0"
echo COMP 491 - Turkce KG LLM Probing Arayuzu baslatiliyor...
python -m streamlit run app.py
pause
