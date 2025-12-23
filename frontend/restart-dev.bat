@echo off
echo Restarting Next.js development server...
taskkill /F /IM node.exe 2>nul
timeout /t 2 /nobreak >nul
npm run dev
