@echo off
rem O atalho do Delta-11 para o Kimi Code no Windows: abre o `kimi` como o ATLAS deste produto, com a casa do Delta-11 (%USERPROFILE%\.delta-11\kimi).
rem Escrito pelo instalador do motor (o --atualizar o troca); a trava do produto nao deixa nenhum agente mexer nele.
rem Sem este atalho o Kimi abriria com a configuracao pessoal do dono, sem os vigias do Delta-11 e com o terminal e os arquivos soltos.
rem A prova no Windows e da etapa 3W do plano; o texto foi conferido pelo pulso do Mac.
setlocal
set "VERSAO_MINIMA_1=2"
set "VERSAO_MINIMA_2=6"
set "VERSAO_MINIMA_3=3"
set "RAIZ=%~dp0"
if not exist "%RAIZ%.delta-11\motor\VERSAO" (
  echo Este atalho precisa ficar na pasta de um produto do Delta-11 - nao achei .delta-11\motor\VERSAO ao lado dele. 1>&2
  exit /b 1
)
where kimi >nul 2>nul
if errorlevel 1 (
  echo O Kimi Code - o comando kimi - nao esta instalado neste computador. Instale-o pelo site do Kimi Code e abra este atalho de novo. 1>&2
  exit /b 1
)
set /a V1=0
set /a V2=0
set /a V3=0
for /f "tokens=1,2,3 delims=." %%a in ('kimi --version 2^>nul') do (
  set /a V1=%%a
  set /a V2=%%b
  set /a V3=%%c
)
set /a ATUAL=V1*1000000+V2*1000+V3
set /a MINIMA=VERSAO_MINIMA_1*1000000+VERSAO_MINIMA_2*1000+VERSAO_MINIMA_3
if %ATUAL% LSS %MINIMA% (
  echo O Kimi Code deste computador e antigo demais para o Delta-11 - precisa da versao %VERSAO_MINIMA_1%.%VERSAO_MINIMA_2%.%VERSAO_MINIMA_3% ou mais nova; este e a %V1%.%V2%.%V3%. 1>&2
  echo Atualize-o rodando: kimi upgrade   - e abra este atalho de novo. 1>&2
  exit /b 1
)
set "KIMI_CODE_HOME=%USERPROFILE%\.delta-11\kimi"
if not exist "%KIMI_CODE_HOME%\vigia.py" goto sem_casa
if not exist "%KIMI_CODE_HOME%\config.toml" goto sem_casa
cd /d "%RAIZ%"
kimi --agent atlas %*
exit /b %errorlevel%
:sem_casa
echo A casa do Delta-11 para o Kimi - %KIMI_CODE_HOME% - nao esta pronta: falta o vigia ou o config.toml. Sem eles o Kimi abriria sem trava. 1>&2
echo Quem mantem o Delta-11 roda de novo o instalador - instalar.py --atualizar - nesta pasta. 1>&2
exit /b 1
