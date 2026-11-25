@echo off
rem O atalho do Delta-11 para o Kilo Code no Windows: abre o `kilo` como o ATLAS deste produto, com a trava ligada.
rem Escrito pelo instalador do motor (o --atualizar o troca); a trava do produto nao deixa nenhum agente mexer nele.
rem Sem este atalho o Kilo abriria sem as duas variaveis abaixo: o prompt levaria as instrucoes pessoais do dono e o ATLAS nao poderia ligar o CRONOS em segundo plano.
rem A prova no Windows e da etapa 3W do plano; o texto foi conferido pelo pulso do Mac.
setlocal
set "VERSAO_MINIMA_1=7"
set "VERSAO_MINIMA_2=8"
set "VERSAO_MINIMA_3=27"
set "RAIZ=%~dp0"
if not exist "%RAIZ%.delta-11\motor\VERSAO" (
  echo Este atalho precisa ficar na pasta de um produto do Delta-11 - nao achei .delta-11\motor\VERSAO ao lado dele. 1>&2
  exit /b 1
)
where kilo >nul 2>nul
if errorlevel 1 (
  echo O Kilo Code - o comando kilo - nao esta instalado neste computador. Instale-o pelo site do Kilo Code e abra este atalho de novo. 1>&2
  exit /b 1
)
set /a V1=0
set /a V2=0
set /a V3=0
for /f "tokens=1,2,3 delims=." %%a in ('kilo --version 2^>nul') do (
  set /a V1=%%a
  set /a V2=%%b
  set /a V3=%%c
)
set /a ATUAL=V1*1000000+V2*1000+V3
set /a MINIMA=VERSAO_MINIMA_1*1000000+VERSAO_MINIMA_2*1000+VERSAO_MINIMA_3
if %ATUAL% LSS %MINIMA% (
  echo O Kilo Code deste computador e antigo demais para o Delta-11 - precisa da versao %VERSAO_MINIMA_1%.%VERSAO_MINIMA_2%.%VERSAO_MINIMA_3% ou mais nova; este e a %V1%.%V2%.%V3%. 1>&2
  echo Atualize-o rodando: kilo upgrade   - e abra este atalho de novo. 1>&2
  exit /b 1
)
if not exist "%RAIZ%.kilo\kilo.jsonc" goto sem_arquivo
if not exist "%RAIZ%.kilo\plugins\delta11-trava.js" goto sem_arquivo
if not exist "%RAIZ%.claude\hooks\delta-11\trava.py" goto sem_arquivo
if not exist "%RAIZ%.claude\hooks\delta-11\servidor-mcp.py" goto sem_arquivo
set "KILO_PURE="
set "KILO_CONFIG="
set "KILO_CONFIG_CONTENT="
set "KILO_CONFIG_DIR="
set "KILO_DISABLE_PROJECT_CONFIG="
set "KILO_DISABLE_CLAUDE_CODE=true"
set "KILO_EXPERIMENTAL_BACKGROUND_SUBAGENTS=true"
cd /d "%RAIZ%"
kilo --agent atlas %*
exit /b %errorlevel%
:sem_arquivo
echo Falta um arquivo do Delta-11 nesta pasta - .kilo\kilo.jsonc, .kilo\plugins\delta11-trava.js, .claude\hooks\delta-11\trava.py ou servidor-mcp.py. Sem ele o Kilo abriria sem trava. 1>&2
echo Quem mantem o Delta-11 roda de novo o instalador - instalar.py --atualizar - nesta pasta. 1>&2
exit /b 1
