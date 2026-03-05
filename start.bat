@echo off
echo Starting FastAPI Server...
start "FastAPI Server" cmd /k "python main.py"

echo Starting Ngrok Tunnel...
start "Ngrok Tunnel" cmd /k "ngrok http 8000 --domain=dihydric-uncontributively-maddie.ngrok-free.dev"

echo Server and Ngrok have been launched in separate windows!
echo Your public URL is: https://dihydric-uncontributively-maddie.ngrok-free.dev
echo ======================================================================
echo [RETELL WEBHOOK URL TO COPY]
echo HTTP POST URL: https://dihydric-uncontributively-maddie.ngrok-free.dev/webhook/retell
echo ======================================================================
pause
