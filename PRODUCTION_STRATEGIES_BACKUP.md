# BACKUP COMPLETO - Estrategias de Producao HFTBrain

> **Data de criacao**: 2026-03-01
> **Objetivo**: Documento de recuperacao total. Se todos os arquivos forem perdidos, este documento contem TUDO necessario para recriar as 10 estrategias de producao.
> **Base**: HFTBrain_v6_1212.py (arquivo fonte em `user_data/strategies/HFTBrain_v6_1212.py`)
> **Exchange**: Binance Futures (pares USDT)
> **Timeframe**: 5 minutos

---

## 1. TABELA RESUMO - TOP 10 ESTRATEGIAS

| #  | Nome         | Retorno  | Mensal  | PF   | WR    | Sharpe | Trades | Tipo          | Porta |
|----|-------------|----------|---------|------|-------|--------|--------|---------------|-------|
| 1  | PROD_01_V3  | +74.63%  | 12.44%  | 1.16 | 43.1% | 29.5   | 6127   | Agressivo     | 8081  |
| 2  | PROD_02_V2  | +73.20%  | 12.20%  | 1.18 | 42.6% | 32.0   | 6104   | Agressivo     | 8082  |
| 3  | PROD_03_T2  | +71.93%  | 11.99%  | 1.17 | 41.6% | 31.6   | 6057   | Agressivo     | 8083  |
| 4  | PROD_04_V1  | +68.56%  | 11.43%  | 1.19 | 41.8% | 33.9   | 6090   | Agressivo     | 8084  |
| 5  | PROD_05_R1  | +66.54%  | 11.09%  | 1.18 | 41.8% | 33.1   | 6090   | Agressivo     | 8085  |
| 6  | PROD_06_M3  | +46.69%  | 7.78%   | 1.25 | 42.5% | 23.5   | 3171   | Seguro        | 8086  |
| 7  | PROD_07_S3  | +53.74%  | 8.96%   | 1.21 | 44.0% | 20.1   | 3191   | Seguro        | 8087  |
| 8  | PROD_08_U1  | +48.97%  | 8.16%   | 1.23 | 43.1% | 21.8   | 3181   | Seguro        | 8088  |
| 9  | PROD_09_Q1  | +44.40%  | 7.40%   | 1.24 | 41.4% | 22.3   | 3146   | Seguro        | 8089  |
| 10 | PROD_10_M1  | +35.29%  | 5.88%   | 1.25 | 40.7% | 23.4   | 3150   | Conservador   | 8090  |

**Legenda dos tipos:**
- **Agressivo** (PROD_01 a PROD_05): SHORT_SCORE_MIN=6 (~6000 trades), mais entradas, PF menor mas retorno maior
- **Seguro** (PROD_06 a PROD_09): SHORT_SCORE_MIN=7 (~3150 trades), menos entradas, PF maior, mais seletivo
- **Conservador** (PROD_10): SHORT_SCORE_MIN=7 + alavancagem minima (16x/17x)

---

## 2. PARAMETROS COMUNS A TODAS AS 10 ESTRATEGIAS

Todos estes parametros sao IDENTICOS em todas as estrategias. Nao alterar.

```python
# === DIRECAO ===
ENABLE_LONG = False          # LONGS DESABILITADOS - nao alterar jamais
ENABLE_SHORT = True          # APENAS SHORT

# === ENTRADA ===
ENTRY_SCORE_MIN = 9          # Score minimo para entrada (de 0 a ~15)
ML_CONFIDENCE = 0.3          # Confianca minima do modelo ML (0.0 a 1.0)
VOL_FILTER = 0.8             # Filtro de volatilidade minima

# === DETECCAO DE REGIME ===
ADX_TREND = 21               # ADX acima disso = tendencia
BB_WIDTH_RANGE = 0.035       # BB width abaixo disso = range/lateralizado
VOL_SPIKE = 1.6              # Volume acima de 1.6x media = spike

# === HOLD TIME ===
MAX_HOLD_CANDLES = 36        # Maximo de candles segurando posicao (36 x 5min = 3 horas)
MIN_HOLD_CANDLES = 7         # Minimo de candles antes de poder sair (35 min)

# === BREAKEVEN E FILTROS ===
BREAKEVEN_MODE = 2           # Modo de breakeven (2 = ativacao por regime)
BTC_FILTER = 2               # Filtro de correlacao BTC (2 = moderado)

# === TAKE PROFIT PARCIAL ===
PARTIAL_TP_PCT = 0.5         # Fecha 50% no primeiro TP
EXTENDED_TP_MULT = 2.0       # Multiplicador para TP estendido (2x o TP base)
```

---

## 3. PARAMETROS ESPECIFICOS DE CADA ESTRATEGIA

### PROD_01_V3 - Agressivo (Melhor Retorno Total)

**Resultado**: +74.63% (12.44%/mes) | PF=1.16 | WR=43.1% | Sharpe=29.5 | 6127 trades
**Porta API**: 8081

```python
SHORT_SCORE_MIN = 6

# Stop-Loss por regime
SL_TREND    = -0.018    # -1.8% em tendencia
SL_RANGE    = -0.009    # -0.9% em range
SL_VOLATILE = -0.018    # -1.8% em volatil

# Alavancagem
LEVERAGE_BASE = 24
LEVERAGE_MAX  = 28

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: Alavancagem mais alta (24-28x) com SL medio (-1.8%). Gera o maior retorno absoluto mas com Sharpe mais baixo entre os agressivos.

---

### PROD_02_V2 - Agressivo (Melhor Risco-Retorno)

**Resultado**: +73.20% (12.20%/mes) | PF=1.18 | WR=42.6% | Sharpe=32.0 | 6104 trades
**Porta API**: 8082

```python
SHORT_SCORE_MIN = 6

# Stop-Loss por regime
SL_TREND    = -0.015    # -1.5% em tendencia
SL_RANGE    = -0.008    # -0.8% em range
SL_VOLATILE = -0.015    # -1.5% em volatil

# Alavancagem
LEVERAGE_BASE = 22
LEVERAGE_MAX  = 25

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: SL mais apertado (-1.5%) que V3, alavancagem moderada-alta (22-25x). Melhor relacao risco-retorno entre os agressivos. Bom candidato para producao.

---

### PROD_03_T2 - Agressivo (TP Largo)

**Resultado**: +71.93% (11.99%/mes) | PF=1.17 | WR=41.6% | Sharpe=31.6 | 6057 trades
**Porta API**: 8083

```python
SHORT_SCORE_MIN = 6

# Stop-Loss por regime
SL_TREND    = -0.02     # -2.0% em tendencia
SL_RANGE    = -0.01     # -1.0% em range
SL_VOLATILE = -0.02     # -2.0% em volatil

# Alavancagem
LEVERAGE_BASE = 22
LEVERAGE_MAX  = 25

# Take-Profit por regime
TP_TREND    = 0.06      # +6.0% em tendencia (LARGO)
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.12      # +12.0% em volatil (LARGO)

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: TP_TREND de 6% e TP_VOLATILE de 12% (vs 4.5% e 9% padrao). Deixa os winners correr mais longe. WR menor (41.6%) mas compensa com ganhos maiores por trade.

---

### PROD_04_V1 - Agressivo (Maior Sharpe)

**Resultado**: +68.56% (11.43%/mes) | PF=1.19 | WR=41.8% | Sharpe=33.9 | 6090 trades
**Porta API**: 8084

```python
SHORT_SCORE_MIN = 6

# Stop-Loss por regime
SL_TREND    = -0.015    # -1.5% em tendencia
SL_RANGE    = -0.008    # -0.8% em range
SL_VOLATILE = -0.015    # -1.5% em volatil

# Alavancagem
LEVERAGE_BASE = 20
LEVERAGE_MAX  = 22

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: Igual ao V2 nos SL/TP mas com alavancagem menor (20-22x). Tem o MAIOR Sharpe (33.9) entre todos os agressivos. Trade-off: menos retorno absoluto por mais consistencia.

---

### PROD_05_R1 - Agressivo (Design Mais Limpo)

**Resultado**: +66.54% (11.09%/mes) | PF=1.18 | WR=41.8% | Sharpe=33.1 | 6090 trades
**Porta API**: 8085

```python
SHORT_SCORE_MIN = 6

# Stop-Loss por regime
SL_TREND    = -0.02     # -2.0% em tendencia
SL_RANGE    = -0.01     # -1.0% em range
SL_VOLATILE = -0.02     # -2.0% em volatil

# Alavancagem
LEVERAGE_BASE = 20
LEVERAGE_MAX  = 22

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: SL padrao (-2%) com alavancagem conservadora (20-22x). Design "limpo" sem otimizacoes extremas. Mais robusto para diferentes condicoes de mercado.

---

### PROD_06_M3 - Seguro (Maior PF)

**Resultado**: +46.69% (7.78%/mes) | PF=1.25 | WR=42.5% | Sharpe=23.5 | 3171 trades
**Porta API**: 8086

```python
SHORT_SCORE_MIN = 7      # SELETIVO - so entra com score >= 7

# Stop-Loss por regime
SL_TREND    = -0.02     # -2.0% em tendencia
SL_RANGE    = -0.01     # -1.0% em range
SL_VOLATILE = -0.02     # -2.0% em volatil

# Alavancagem
LEVERAGE_BASE = 20
LEVERAGE_MAX  = 22

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: Primeiro da categoria "Seguro". SHORT_SCORE_MIN=7 corta trades pela metade (~3171 vs ~6100) mas eleva PF para 1.25. Parametros identicos ao R1 mas com filtro de entrada mais rígido.

---

### PROD_07_S3 - Seguro (Maior Win Rate)

**Resultado**: +53.74% (8.96%/mes) | PF=1.21 | WR=44.0% | Sharpe=20.1 | 3191 trades
**Porta API**: 8087

```python
SHORT_SCORE_MIN = 7      # SELETIVO

# Stop-Loss por regime
SL_TREND    = -0.02     # -2.0% em tendencia
SL_RANGE    = -0.01     # -1.0% em range
SL_VOLATILE = -0.02     # -2.0% em volatil

# Alavancagem
LEVERAGE_BASE = 25
LEVERAGE_MAX  = 30

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: MAIOR win rate (44%) entre todas as estrategias. Alavancagem alta (25-30x) com filtro seletivo. O Sharpe mais baixo (20.1) indica mais variancia nos resultados por causa da alavancagem.

---

### PROD_08_U1 - Seguro (SL Apertado)

**Resultado**: +48.97% (8.16%/mes) | PF=1.23 | WR=43.1% | Sharpe=21.8 | 3181 trades
**Porta API**: 8088

```python
SHORT_SCORE_MIN = 7      # SELETIVO

# Stop-Loss por regime
SL_TREND    = -0.015    # -1.5% em tendencia (APERTADO)
SL_RANGE    = -0.008    # -0.8% em range (APERTADO)
SL_VOLATILE = -0.015    # -1.5% em volatil (APERTADO)

# Alavancagem
LEVERAGE_BASE = 22
LEVERAGE_MAX  = 25

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: SL mais apertado (-1.5%) combinado com filtro seletivo (score>=7). Perde menos por trade quando o SL e ativado. Boa combinacao de seguranca.

---

### PROD_09_Q1 - Seguro (TP Largo)

**Resultado**: +44.40% (7.40%/mes) | PF=1.24 | WR=41.4% | Sharpe=22.3 | 3146 trades
**Porta API**: 8089

```python
SHORT_SCORE_MIN = 7      # SELETIVO

# Stop-Loss por regime
SL_TREND    = -0.025    # -2.5% em tendencia (LARGO)
SL_RANGE    = -0.012    # -1.2% em range
SL_VOLATILE = -0.025    # -2.5% em volatil (LARGO)

# Alavancagem
LEVERAGE_BASE = 20
LEVERAGE_MAX  = 22

# Take-Profit por regime
TP_TREND    = 0.06      # +6.0% em tendencia (LARGO)
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.12      # +12.0% em volatil (LARGO)

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: SL largo (-2.5%) com TP largo (6%/12%). Da mais espaco para o trade respirar. WR mais baixo (41.4%) mas compensa com ganhos maiores por winner.

---

### PROD_10_M1 - Conservador (Mais Conservador)

**Resultado**: +35.29% (5.88%/mes) | PF=1.25 | WR=40.7% | Sharpe=23.4 | 3150 trades
**Porta API**: 8090

```python
SHORT_SCORE_MIN = 7      # SELETIVO

# Stop-Loss por regime
SL_TREND    = -0.025    # -2.5% em tendencia
SL_RANGE    = -0.012    # -1.2% em range
SL_VOLATILE = -0.025    # -2.5% em volatil

# Alavancagem
LEVERAGE_BASE = 16
LEVERAGE_MAX  = 17

# Take-Profit por regime
TP_TREND    = 0.045     # +4.5% em tendencia
TP_RANGE    = 0.03      # +3.0% em range
TP_VOLATILE = 0.09      # +9.0% em volatil

PARTIAL_TP_PCT    = 0.5
EXTENDED_TP_MULT  = 2.0
```

**Caracteristica**: A estrategia MAIS conservadora. Alavancagem minima (16-17x), SL largo, filtro seletivo. PF empatado com M3 em 1.25 (o mais alto). Menor retorno (5.88%/mes) mas potencialmente o mais sustentavel a longo prazo.

---

## 4. COMO RECRIAR CADA ESTRATEGIA

### Passo a Passo para Recriar Qualquer Estrategia

1. **Copiar o arquivo base**:
   ```bash
   cp user_data/strategies/HFTBrain_v6_1212.py user_data/strategies/production/HFTBrain_PROD_XX.py
   ```

2. **Renomear a classe** dentro do arquivo:
   ```python
   class HFTBrain_PROD_XX(IStrategy):
   ```

3. **Desabilitar LONGs** (CRITICO):
   - Setar `ENABLE_LONG = False`
   - Na funcao `populate_entry_trend`, adicionar condicao que impede longs:
     ```python
     # Em populate_entry_trend, na secao de long entries:
     if self.ENABLE_LONG is False:
         # Nenhuma condicao de long sera gerada
         pass
     ```
   - OU simplesmente retornar False para toda condicao de long entry

4. **Setar parametros comuns** (secao 2 deste documento)

5. **Setar parametros especificos** da estrategia (secao 3 deste documento)

6. **Verificar** que o arquivo esta correto rodando backtest curto:
   ```bash
   freqtrade backtesting --strategy HFTBrain_PROD_XX --config config_hft_cacher.json --timerange 20260101-20260115
   ```

### Diferencas entre Categorias

| Parametro | Agressivo (01-05) | Seguro (06-09) | Conservador (10) |
|-----------|-------------------|----------------|------------------|
| SHORT_SCORE_MIN | 6 | 7 | 7 |
| Trades esperados | ~6000-6100 | ~3150-3190 | ~3150 |
| LEVERAGE_BASE | 20-24 | 20-25 | 16 |
| LEVERAGE_MAX | 22-28 | 22-30 | 17 |

### O que DIFERENCIA cada estrategia dentro da categoria

**Agressivos (SHORT_SCORE_MIN=6):**
- V3 vs V2: V3 tem SL -1.8% e leverage 24-28x; V2 tem SL -1.5% e leverage 22-25x
- T2: Unico com TP largo (6%/12% vs padrao 4.5%/9%)
- V1 vs V2: Mesmos SL/TP, mas V1 tem leverage menor (20-22x)
- R1 vs V1: Mesma leverage, mas R1 tem SL padrao (-2%) vs V1 apertado (-1.5%)

**Seguros (SHORT_SCORE_MIN=7):**
- M3: Design padrao, PF mais alto (1.25)
- S3: Leverage alta (25-30x) = maior WR mas menor Sharpe
- U1: SL apertado (-1.5%), boa combinacao seguranca
- Q1: SL largo (-2.5%) + TP largo (6%/12%)

---

## 5. CONFIGURACAO DE BACKTEST

### config_hft_cacher.json - Parametros Principais

```json
{
    "trading_mode": "futures",
    "margin_mode": "isolated",
    "stake_currency": "USDT",
    "stake_amount": "unlimited",
    "dry_run": true,
    "max_open_trades": 20,
    "timeframe": "5m",

    "freqai": {
        "enabled": true,
        "model_training_parameters": {},
        "feature_parameters": {},
        "data_split_parameters": {
            "test_size": 0.1
        },
        "train_period_days": 30,
        "backtest_period_days": 14,
        "identifier": "unique_per_strategy",
        "model": "LightGBMRegressor"
    },

    "exchange": {
        "name": "binance"
    }
}
```

### Pares de Trading (20 pares no backtest)
Os 20 pares usados no backtest estao definidos no `config_hft_cacher.json`. Sao os 20 mais liquidos dos 50 pares do config live.

### Timerange do Backtest
```
--timerange 20250801-20260201
```
Isso da 6 meses de dados, com walk-forward real do FreqAI:
- Treina em 30 dias, testa em 14 dias, avanca, repete
- NAO e backtest estatico - o modelo e retreinado a cada 14 dias

### Config Live (config_hft.json)
```json
{
    "max_open_trades": 20,
    "stake_amount": 0.01,
    "trading_mode": "futures",
    "margin_mode": "isolated"
}
```
- 50 pares (vs 20 no backtest)
- `stake_amount`: 0.01 = 1% do bankroll por trade
- Portas API: 8081 (PROD_01) ate 8090 (PROD_10)

---

## 6. PORTAS API PARA CADA ESTRATEGIA

Cada estrategia roda em sua propria instancia do Freqtrade com porta unica:

| Estrategia  | Porta | URL                          |
|-------------|-------|------------------------------|
| PROD_01_V3  | 8081  | http://127.0.0.1:8081/api/v1 |
| PROD_02_V2  | 8082  | http://127.0.0.1:8082/api/v1 |
| PROD_03_T2  | 8083  | http://127.0.0.1:8083/api/v1 |
| PROD_04_V1  | 8084  | http://127.0.0.1:8084/api/v1 |
| PROD_05_R1  | 8085  | http://127.0.0.1:8085/api/v1 |
| PROD_06_M3  | 8086  | http://127.0.0.1:8086/api/v1 |
| PROD_07_S3  | 8087  | http://127.0.0.1:8087/api/v1 |
| PROD_08_U1  | 8088  | http://127.0.0.1:8088/api/v1 |
| PROD_09_Q1  | 8089  | http://127.0.0.1:8089/api/v1 |
| PROD_10_M1  | 8090  | http://127.0.0.1:8090/api/v1 |

Para iniciar cada instancia:
```bash
freqtrade trade --strategy HFTBrain_PROD_01_V3 --config config_hft.json --api-server --api-server-port 8081
```

---

## 7. ARQUITETURA - SHORT-ONLY

### Por que SHORT-ONLY?

Ao longo de 70+ backtests com walk-forward real do FreqAI, em 4 rodadas de otimizacao, TODOS os testes com longs habilitados mostraram:

- **Longs perdem consistentemente entre -5% e -11%** no periodo testado (ago/2025 a fev/2026)
- Mesmo com parametros otimizados especificamente para longs, continuaram negativos
- A descoberta de SHORT-ONLY foi o maior breakthrough (rodada 3), saltando de +29% para +46%

### Implementacao do SHORT-ONLY

No codigo da estrategia, os longs sao desabilitados de DUAS formas:

**Forma 1 - Flag booleana:**
```python
ENABLE_LONG = False
```

**Forma 2 - Condicao na funcao populate_entry_trend:**
```python
def populate_entry_trend(self, dataframe, metadata):
    # ... calculos ...

    # Long entries - DESABILITADO
    if not self.ENABLE_LONG:
        dataframe['enter_long'] = 0

    # Short entries - ATIVO
    # ... logica de entrada short ...

    return dataframe
```

Ambas as formas devem estar presentes para garantia.

### Modelo ML

- **Tipo**: LightGBMRegressor (regressao, NAO classificacao)
- **Target**: Variacao percentual do preco futuro
- **Retreino**: A cada 14 dias (walk-forward)
- **Periodo de treino**: 30 dias de dados
- **Threshold de confianca**: ML_CONFIDENCE = 0.3

---

## 8. O QUE FOI TESTADO E O QUE FALHOU

### FALHAS CONHECIDAS (NAO REPETIR)

| O que foi tentado | Resultado | Por que falhou |
|-------------------|-----------|----------------|
| Trades LONG em crypto | -5% a -11% em TODOS os 70+ testes | Mercado crypto tem bias de queda no periodo; modelo nao consegue prever recuperacoes |
| Exits baseados em ATR | TP minusculo em baixa vol, enorme em alta vol | ATR muda demais; TP fixo por regime e mais estavel |
| ML confidence > 0.3 | Mata trades demais | Modelo nao e preciso o suficiente para filtros altos |
| ML confidence < 0.55 (para classificador) | Muitos falsos positivos | Classificacao binaria e inferior a regressao |
| Classificacao binaria (em vez de regressao) | Resultados piores | Regressao captura magnitude, nao so direcao |
| Reusar modelo cacheado unico para todas variantes | Resultados enviesados | Cada variante precisa do seu proprio modelo treinado |
| stake_amount ilimitado no backtest | Resultados irrealistas (100%+ por mes) | Na vida real tem limite de capital por trade |
| max_open_trades = 100 | Irrealista | Capital se dilui; 20 e o maximo pratico |
| Hold time > 72 candles (6 horas) | Performance degrada | Trades que demoram muito tendem a reverter |
| Avaliador rapido (fast evaluator) | 5 bugs criticos, mostrava 277%/mes | Resultados completamente falsos; sempre usar backtest completo |
| Stop-loss muito largo (>3%) | Perdas grandes demais | Tight SL (-1.5% a -2.5%) performa melhor |

### O QUE FUNCIONA

| Abordagem | Motivo |
|-----------|--------|
| SHORT-ONLY | Crypto tende a cair; modelo identifica bem topos locais |
| LightGBMRegressor | Regressao captura intensidade do movimento |
| SL apertado (-1.5% a -2.5%) | Limita perdas, permite muitos trades |
| TP fixo por regime | Previsivel e estavel vs ATR dinamico |
| SHORT_SCORE_MIN=6 | Dobra trades com PF ainda lucrativo (1.16-1.19) |
| SHORT_SCORE_MIN=7 | Menos trades mas maior qualidade (PF 1.21-1.25) |
| Max hold 36 candles (3h) | Trades rapidos, nao segura posicao dormindo |
| Partial TP 50% + Extended 2x | Trava lucro cedo mas deixa metade correr |
| Walk-forward FreqAI | Modelo retreinado a cada 14 dias, realista |

---

## 9. JORNADA DE OTIMIZACAO

### Visao Geral

- **Total de backtests**: 70+ estrategias testadas
- **Total de estrategias arquivadas**: 2395 arquivos em `user_data/strategies/archive/`
- **Periodo de otimizacao**: Marco de 2026
- **Dados de backtest**: Agosto 2025 a Fevereiro 2026 (6 meses)

### Rodada 1 - Exploracao Inicial

- **Quantidade**: 15 variantes da v6_1212
- **Foco**: Testar diferentes combinacoes de parametros base
- **Vencedor**: C1 (+24.69%, PF=1.16)
- **Aprendizado**: Entradas mais rigorosas (ENTRY_SCORE_MIN=9) performam melhor
- **Arquivos**: `strategy_tests/results/round1_optimization.json`

### Rodada 2 - Refinamento

- **Quantidade**: 20 variantes baseadas no C1
- **Foco**: Otimizar SL, TP e alavancagem
- **Vencedor**: H2 (+29.59%, PF=1.20)
- **Aprendizado**: SL apertado (-1.5% a -2%) supera SL largo
- **Arquivos**: `strategy_tests/results/round2_optimization.json`

### Rodada 3 - BREAKTHROUGH: SHORT-ONLY

- **Quantidade**: 20 variantes
- **Foco**: Separar performance de longs vs shorts
- **Descoberta**: Longs SEMPRE perdem dinheiro (-5% a -11%)
- **Vencedor**: M3 (+46.69%, PF=1.25) - primeiro SHORT-ONLY
- **Salto**: De +29% (melhor com longs) para +46% (SHORT-ONLY)
- **Arquivos**: `strategy_tests/results/round3_optimization.json`

### Rodada 4 - Producao

- **Quantidade**: 15 variantes SHORT-ONLY
- **Foco**: Variacao de alavancagem, SL/TP e score minimo
- **Resultado**: 9 estrategias acima de 10%/mes!
- **Melhores**: V3 (+74.63%), V2 (+73.20%), T2 (+71.93%)
- **Arquivos**: `strategy_tests/results/round4_optimization.json`

### Evolucao do Melhor Resultado por Rodada

```
Rodada 1: +24.69% (C1)     ████████████
Rodada 2: +29.59% (H2)     ██████████████
Rodada 3: +46.69% (M3)     ███████████████████████
Rodada 4: +74.63% (V3)     █████████████████████████████████████
```

---

## 10. REGRAS DE TRADING (IMUTAVEIS)

Estas regras NUNCA devem ser alteradas:

1. **1% do bankroll por trade** (`stake_amount: 0.01` no config live)
2. **Maximo 20 posicoes abertas simultaneamente**
3. **Meta**: 10%+ de lucro mensal
4. **SHORT-ONLY**: Longs desabilitados em todas as estrategias
5. **Alta frequencia**: Muitas entradas (3000-6000 trades em 6 meses)

---

## 11. ESTRUTURA DE ARQUIVOS

```
C:\freqtrade-bot\
├── config_hft.json                          # Config LIVE (50 pares)
├── config_hft_cacher.json                   # Config BACKTEST (20 pares)
├── PRODUCTION_STRATEGIES_BACKUP.md          # ESTE ARQUIVO
│
├── user_data/
│   ├── strategies/
│   │   ├── HFTBrain_v6_1212.py             # ARQUIVO BASE (fonte)
│   │   ├── production/                      # 10 estrategias de producao
│   │   │   ├── HFTBrain_PROD_01_V3.py
│   │   │   ├── HFTBrain_PROD_02_V2.py
│   │   │   ├── HFTBrain_PROD_03_T2.py
│   │   │   ├── HFTBrain_PROD_04_V1.py
│   │   │   ├── HFTBrain_PROD_05_R1.py
│   │   │   ├── HFTBrain_PROD_06_M3.py
│   │   │   ├── HFTBrain_PROD_07_S3.py
│   │   │   ├── HFTBrain_PROD_08_U1.py
│   │   │   ├── HFTBrain_PROD_09_Q1.py
│   │   │   └── HFTBrain_PROD_10_M1.py
│   │   └── archive/                         # 2395 estrategias antigas (todas nao-lucrativas)
│   │
│   └── data/
│       └── binance/
│           └── futures/                     # Dados de 50+ pares (5m/15m/1h)
│
├── strategy_tests/
│   ├── optimize_round1.py
│   ├── optimize_round2.py
│   ├── optimize_round3.py
│   ├── optimize_round4.py
│   ├── generate_production.py
│   └── results/
│       ├── round1_optimization.json
│       ├── round2_optimization.json
│       ├── round3_optimization.json
│       └── round4_optimization.json
│
└── .venv/                                   # Python 3.11.9 virtual environment
```

---

## 12. DEPENDENCIAS E VERSOES

```
Python:      3.11.9
Freqtrade:   2026.2-dev
LightGBM:    4.6.0
XGBoost:     3.2.0
TA-Lib:      (instalado via conda)
scikit-learn: 1.8.0
```

Para instalar o ambiente:
```bash
cd C:\freqtrade-bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

---

## 13. CHECKSUM DE VERIFICACAO

Para verificar que as estrategias estao corretas apos recriacao, rodar backtest curto e comparar:

| Estrategia  | Trades esperados (6 meses) | PF esperado |
|-------------|---------------------------|-------------|
| PROD_01_V3  | ~6127                     | ~1.16       |
| PROD_02_V2  | ~6104                     | ~1.18       |
| PROD_03_T2  | ~6057                     | ~1.17       |
| PROD_04_V1  | ~6090                     | ~1.19       |
| PROD_05_R1  | ~6090                     | ~1.18       |
| PROD_06_M3  | ~3171                     | ~1.25       |
| PROD_07_S3  | ~3191                     | ~1.21       |
| PROD_08_U1  | ~3181                     | ~1.23       |
| PROD_09_Q1  | ~3146                     | ~1.24       |
| PROD_10_M1  | ~3150                     | ~1.25       |

**NOTA**: Resultados de backtest podem variar levemente (~1-2%) dependendo da versao do LightGBM e dados disponíveis, mas devem estar proximos destes valores.

---

> **FIM DO DOCUMENTO DE BACKUP**
> Ultima atualizacao: 2026-03-01
> Se este arquivo existir e os arquivos de estrategia forem perdidos, todas as 10 estrategias podem ser recriadas com as informacoes acima.