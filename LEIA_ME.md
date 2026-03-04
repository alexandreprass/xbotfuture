# ============================================================
# GUIA COMPLETO - SEU BOT DE TRADING FREQTRADE
# ============================================================

## ESTRUTURA DE ARQUIVOS
```
C:\freqtrade-bot\
  config.json                    → Configuracoes principais
  1_INICIAR_BOT_SIMULADO.bat    → Inicia o bot (modo seguro)
  2_BAIXAR_DADOS.bat            → Baixa dados historicos
  3_BACKTEST.bat                → Testa nos dados historicos
  4_OTIMIZAR_PARAMETROS.bat     → ML para achar melhores parametros
  user_data\
    strategies\
      EstrategiaML.py           → Sua estrategia de trading
    data\                       → Dados historicos baixados
    backtest_results\           → Resultados dos backtests
    logs\                       → Logs do bot
```

## ORDEM RECOMENDADA PARA COMECAR

### PASSO 1 - Baixe os dados historicos
Abra: `2_BAIXAR_DADOS.bat`
Aguarde o download de 90 dias de dados da Binance.

### PASSO 2 - Teste no historico (backtest)
Abra: `3_BACKTEST.bat`
Veja como a estrategia teria performado.
- Lucro total positivo? Bom sinal!
- Sharpe Ratio > 1.0? Excelente!
- Max Drawdown < 20%? Seguro!

### PASSO 3 - Otimize os parametros (ML)
Abra: `4_OTIMIZAR_PARAMETROS.bat`
O algoritmo testa 200 combinacoes e acha os melhores parametros.
Demora ~1h mas vale muito a pena.

### PASSO 4 - Rode em simulacao
Abra: `1_INICIAR_BOT_SIMULADO.bat`
O bot opera com dinheiro VIRTUAL por pelo menos 2 semanas.

### PASSO 5 - Acompanhe pelo navegador
Acesse: http://localhost:8080
Usuario: freqtrade
Senha: senha123

## COMO COLOCAR DINHEIRO REAL (so depois de testar muito!)
1. Crie uma API Key na Binance (SEM permissao de saque!)
2. Abra config.json
3. Coloque sua key e secret no campo "exchange"
4. Mude "dry_run": true para "dry_run": false
5. Reduza stake_amount para um valor baixo (ex: 10 USDT)

## AVISOS IMPORTANTES
- NUNCA use dinheiro real sem testar pelo menos 2 semanas em simulacao
- NUNCA coloque permissao de SAQUE na API Key da Binance
- Comece com valores pequenos (10-20 USDT por trade)
- Alavancagem de 3x ja e arriscada - nao aumente
- Prejuizos sao possiveis mesmo com boa estrategia

## COMANDOS UTEIS (PowerShell)
cd C:\freqtrade-bot
.\.venv\Scripts\freqtrade.exe --help
.\.venv\Scripts\freqtrade.exe trade-info --strategy EstrategiaML --config config.json
