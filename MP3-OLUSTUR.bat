@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ===============================================
echo   Hakikat Dergisi - Istedigin Sayiyi MP3 Yap
echo ===============================================
echo.
set /p SAYI=MP3 yapilacak sayi numarasi (ornek: 399 veya 398,397): 
if "%SAYI%"=="" goto :eof
echo.
echo Ses secin:
echo   1 - Ahmet (Erkek, Turkce Neural)
echo   2 - Emel  (Kadin, Turkce Neural)
set /p SESSEC=Secim (1 veya 2, varsayilan 1): 
set VOICE=tr-TR-AhmetNeural
if "%SESSEC%"=="2" set VOICE=tr-TR-EmelNeural
echo.
echo Gerekli kutuphane kontrol ediliyor...
python -m pip install --quiet --upgrade edge-tts
echo.
echo %SAYI%. sayi MP3'e cevriliyor (%VOICE%)...
python mp3_uret.py --issues "%SAYI%" --voice "%VOICE%" --out-dir mp3_out
echo.
echo Tamamlandi! Dosyalar "mp3_out" klasorunde aciliyor...
explorer "%~dp0mp3_out"
pause
