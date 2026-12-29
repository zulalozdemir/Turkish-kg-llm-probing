@echo off
cd /d "%~dp0"
echo COMP 491 - Turkish KG LLM Probing demo is starting...
python -m streamlit run app.py
pause
