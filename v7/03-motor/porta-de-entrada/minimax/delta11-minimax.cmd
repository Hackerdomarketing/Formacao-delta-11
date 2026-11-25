@echo off
rem O atalho do Delta-11 para o MiniMax no Windows: abre o `codex` (o Codex, com o MiniMax como cerebro) neste produto, com a casa do Delta-11 (%USERPROFILE%\.delta-11\codex-minimax).
rem Escrito pelo instalador do motor (o --atualizar o troca); a trava do produto nao deixa nenhum agente mexer nele.
rem A chave do MiniMax NUNCA esta aqui nem em arquivo do produto: o atalho a tira do arquivo de chaves do Delta-11 na hora e a entrega so ao processo do codex.
rem O caminho do ajudante que tira a chave fica na casa (ajudante-do-cofre.txt: linha 1 o Python, linha 2 o chave-do-cofre.py), porque este arquivo vai para o git do produto.
rem Este atalho nunca foi executado no Windows pelo pulso do Mac: o texto foi conferido, e a prova de verdade e do ensaio no Windows.
setlocal
set "VERSAO_MINIMA_1=0"
set "VERSAO_MINIMA_2=170"
set "VERSAO_MINIMA_3=0"
set "RAIZ=%~dp0"
if not exist "%RAIZ%.delta-11\motor\VERSAO" (
  echo Este atalho precisa ficar na pasta de um produto do Delta-11 - nao achei .delta-11\motor\VERSAO ao lado dele. 1>&2
  exit /b 1
)
where codex >nul 2>nul
if errorlevel 1 (
  echo O Codex - o comando codex - nao esta instalado neste computador. Instale-o com npm install -g @openai/codex e abra este atalho de novo. 1>&2
  exit /b 1
)
rem O codex --version diz "codex-cli 0.170.0": a versao e a ultima palavra da linha.
set "LINHA_DA_VERSAO="
set "TEXTO_DA_VERSAO="
for /f "tokens=*" %%a in ('codex --version 2^>nul') do set "LINHA_DA_VERSAO=%%a"
if defined LINHA_DA_VERSAO for %%t in (%LINHA_DA_VERSAO%) do set "TEXTO_DA_VERSAO=%%t"
set /a V1=0
set /a V2=0
set /a V3=0
for /f "tokens=1,2,3 delims=.-" %%a in ("%TEXTO_DA_VERSAO%") do (
  set /a V1=%%a
  set /a V2=%%b
  set /a V3=%%c
)
set /a ATUAL=V1*1000000+V2*1000+V3
set /a MINIMA=VERSAO_MINIMA_1*1000000+VERSAO_MINIMA_2*1000+VERSAO_MINIMA_3
if %ATUAL% LSS %MINIMA% (
  echo O Codex deste computador e antigo demais para o Delta-11 - precisa da versao %VERSAO_MINIMA_1%.%VERSAO_MINIMA_2%.%VERSAO_MINIMA_3% ou mais nova; este e a %V1%.%V2%.%V3%. 1>&2
  echo Atualize-o do mesmo jeito que o instalou - npm install -g @openai/codex@latest - e abra este atalho de novo. 1>&2
  exit /b 1
)
set "CASA=%USERPROFILE%\.delta-11\codex-minimax"
if not exist "%CASA%\config.toml" goto sem_casa
if not exist "%CASA%\ajudante-do-cofre.txt" goto sem_casa
findstr /b /l /c:"# >>> delta-11 " "%CASA%\config.toml" >nul 2>nul
if errorlevel 1 goto sem_casa
findstr /b /l /c:"model_provider = " "%CASA%\config.toml" >nul 2>nul
if errorlevel 1 goto sem_casa
set "PYTHON="
set "AJUDANTE="
rem As duas linhas pelo for /f, que aceita o fim de linha LF que o instalador grava.
for /f "usebackq delims=" %%a in ("%CASA%\ajudante-do-cofre.txt") do if not defined PYTHON set "PYTHON=%%a"
for /f "usebackq skip=1 delims=" %%a in ("%CASA%\ajudante-do-cofre.txt") do if not defined AJUDANTE set "AJUDANTE=%%a"
if not defined PYTHON goto sem_ajudante
if not defined AJUDANTE goto sem_ajudante
if not exist "%PYTHON%" goto sem_ajudante
if not exist "%AJUDANTE%" goto sem_ajudante
rem Quem paga o MiniMax e a IA que a VERSAO deste produto diz: a assinatura - o M Plan - ou a chave da API paga por uso.
set "IA_BRUTO="
for /f "tokens=2 delims=:" %%i in ('findstr /r /c:"^ *.ia.:" "%RAIZ%.delta-11\motor\VERSAO"') do set "IA_BRUTO=%%i"
if not defined IA_BRUTO goto ia_errada
set "IA=%IA_BRUTO: =%"
set "IA=%IA:"=%"
set "IA=%IA:,=%"
set "ENTRADA="
if "%IA%"=="minimax-assinatura" set "ENTRADA=ASSINATURA_MINIMAX"
if "%IA%"=="minimax-api" set "ENTRADA=API_MINIMAX"
if "%IA%"=="minimax" set "ENTRADA=API_MINIMAX"
if not defined ENTRADA goto ia_errada
rem A chave: o ajudante a imprime e so ela entra na variavel. O comando comeca por call, e nao por aspas, para o cmd nao comer as aspas do caminho do Python.
set "MINIMAX_API_KEY="
for /f "delims=" %%k in ('call "%PYTHON%" -I -B "%AJUDANTE%" %ENTRADA% 2^>nul') do set "MINIMAX_API_KEY=%%k"
if not defined MINIMAX_API_KEY goto sem_chave
set "CODEX_HOME=%CASA%"
cd /d "%RAIZ%"
codex %*
exit /b %errorlevel%
:sem_casa
echo A casa do Delta-11 para o MiniMax - %CASA% - nao esta pronta: falta o config.toml com o fornecedor MiniMax ou o ajudante-do-cofre.txt. 1>&2
echo Quem mantem o Delta-11 roda de novo o instalador - instalar.py --atualizar - nesta pasta. 1>&2
exit /b 1
:sem_ajudante
echo O ajudante que tira a chave do MiniMax nao esta onde a casa diz - %AJUDANTE% - o Delta-11 mudou de lugar neste computador. 1>&2
echo Quem mantem o Delta-11 roda de novo o instalador - instalar.py --atualizar - nesta pasta. 1>&2
exit /b 1
:ia_errada
set "FERRAMENTAS="
for %%i in ("%AJUDANTE%") do set "FERRAMENTAS=%%~dpi"
echo A IA deste produto nao e o MiniMax, e o atalho delta11-minimax so abre com ele. 1>&2
echo Para usar o MiniMax pela assinatura, rode: "%PYTHON%" "%FERRAMENTAS%trocar-ia.py" "%RAIZ:~0,-1%" minimax-assinatura 1>&2
echo Ou, pela chave paga por uso, troque minimax-assinatura por minimax-api. Depois abra este atalho de novo. 1>&2
exit /b 1
:sem_chave
echo Falta a chave do MiniMax - a entrada %ENTRADA% - o atalho nao a achou no arquivo de chaves do Delta-11. 1>&2
echo Ponha no arquivo %USERPROFILE%\.delta-11\chaves-das-ias.env uma linha assim: %ENTRADA%=a-sua-chave-aqui 1>&2
echo Ou guarde pelo terminal, sem mostrar a chave: "%PYTHON%" "%AJUDANTE%" --guardar %ENTRADA% - e abra este atalho de novo. 1>&2
exit /b 1
