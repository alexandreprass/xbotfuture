"""
strategy_generator.py
Gera variações da CacadorDeTendencias_v44 com parâmetros diferentes.
Cada variação usa o MESMO identifier FreqAI (reutiliza cache treinado).
"""

import os
import json
import itertools
import random
from datetime import datetime

BASE_DIR      = r"C:\freqtrade-bot"
STRATEGIES_DIR = os.path.join(BASE_DIR, "user_data", "strategies")
TASKS_FILE    = os.path.join(BASE_DIR, "agentes", "tasks.json")

# ─── ESPAÇO DE BUSCA DE PARÂMETROS ────────────────────────────────────────────
# VERSAO 2: foco em otimizar exits (principal alavanca de melhoria).
# Analise: v70 (melhor) tem PF=0.94, WR=58.7%, avg_win=4% stake, avg_loss=6% stake.
# Para 20%/mes precisamos avg_win >= 8% stake com WR ~59%.
# Solucao: aumentar TREND_TP/STRONG_TP de 4% para 6-10% + MAX_DURATION 2-4h.
PARAM_SPACE = {
    # Entrada: variação em torno do ótimo de v70 (THRESHOLD=0.50, DI=12)
    "ADX_TREND_MIN":       [18, 20, 22, 25],
    "ADX_STRONG_MIN":      [25, 28, 30, 33],
    "BB_WIDTH_TREND_MIN":  [0.018, 0.020, 0.025, 0.030],
    "BB_WIDTH_RANGE_MAX":  [0.035, 0.040, 0.045, 0.050],
    "BB_SQUEEZE_RATIO":    [0.55, 0.60, 0.65, 0.70],
    "RSI_LONG_MIN":        [32, 35, 38, 42],
    "RSI_LONG_MAX":        [68, 70, 72, 75],
    "RSI_SHORT_MIN":       [25, 28, 30, 32],
    "RSI_SHORT_MAX":       [58, 62, 65, 68],
    "RSI_RANGE_LONG_MAX":  [28, 30, 32, 35],
    "RSI_RANGE_SHORT_MIN": [62, 65, 68, 70],
    "VOL_RATIO_MIN":       [0.5, 0.6, 0.7, 0.8],
    "VOL_RATIO_RANGE":     [0.4, 0.5, 0.6],
    "ATR_PCT_MIN":         [0.0005, 0.0007, 0.0009, 0.0012],
    # Threshold: 0.48-0.55 (perto do ótimo v70=0.50)
    "FREQAI_THRESHOLD":    [0.48, 0.50, 0.52, 0.55, 0.58],
    # DI: 8-16 (perto do ótimo v70=12)
    "DI_GAP_STRONG":       [8, 10, 12, 14, 16],
    # Stop: manter amplo para evitar ruido em 5m (0.5-0.7% de movimento de preco)
    "stoploss":            [-0.05, -0.06, -0.07],
    # ALVOS DE SAIDA VARIAVEIS (principal mudança v2):
    # Alvo alto para trend = deixar winners correrem + = maior avg_win
    # Com WR=58.7% e avg_win=8%, avg_loss=6%: E=+2.2%/trade => 20%/mes
    "RANGE_TP":            [0.018, 0.025, 0.030],
    "BREAKOUT_TP":         [0.025, 0.035, 0.045],
    "TREND_TP":            [0.050, 0.060, 0.070, 0.080],
    "STRONG_TP":           [0.070, 0.080, 0.090, 0.100],
    # Max duration: aumentar para 2-4h permite atingir alvos maiores
    "MAX_DURATION":        [7200, 10800, 14400],
}

TEMPLATE = '''from freqtrade.strategy import IStrategy
from freqtrade.persistence import Trade
import talib.abstract as ta
import numpy as np
from pandas import DataFrame
from datetime import datetime


class CacadorDeTendencias_v{version}(IStrategy):
    """
    v{version} gerada automaticamente pelo strategy_generator
    Baseada em v44 | Parametros: {params_summary}
    DNA FreqAI identico a v44 (reutiliza cache modelo_v44_base)
    """

    INTERFACE_VERSION = 3
    can_short: bool = True
    timeframe = "5m"

    ADX_TREND_MIN       = {ADX_TREND_MIN}
    ADX_STRONG_MIN      = {ADX_STRONG_MIN}
    BB_WIDTH_TREND_MIN  = {BB_WIDTH_TREND_MIN}
    BB_WIDTH_RANGE_MAX  = {BB_WIDTH_RANGE_MAX}
    BB_SQUEEZE_RATIO    = {BB_SQUEEZE_RATIO}
    RSI_LONG_MIN        = {RSI_LONG_MIN}
    RSI_LONG_MAX        = {RSI_LONG_MAX}
    RSI_SHORT_MIN       = {RSI_SHORT_MIN}
    RSI_SHORT_MAX       = {RSI_SHORT_MAX}
    RSI_RANGE_LONG_MAX  = {RSI_RANGE_LONG_MAX}
    RSI_RANGE_SHORT_MIN = {RSI_RANGE_SHORT_MIN}
    VOL_RATIO_MIN       = {VOL_RATIO_MIN}
    VOL_RATIO_RANGE     = {VOL_RATIO_RANGE}
    ATR_PCT_MIN         = {ATR_PCT_MIN}
    FREQAI_THRESHOLD    = {FREQAI_THRESHOLD}
    DI_GAP_STRONG       = {DI_GAP_STRONG}
    # TP/duration — definidos abaixo junto com stoploss

    stoploss = {stoploss}
    trailing_stop = False
    minimal_roi = {{"0": 0.99}}  # desativado — exits via custom_exit

    # Alvos de saida variaveis (otimizados por versao)
    RANGE_TP     = {RANGE_TP}
    BREAKOUT_TP  = {BREAKOUT_TP}
    TREND_TP     = {TREND_TP}
    STRONG_TP    = {STRONG_TP}
    MAX_DURATION = {MAX_DURATION}

    use_exit_signal = False
    use_custom_stoploss = False
    process_only_new_candles = True
    startup_candle_count: int = 210

    # ═══ FEATURE ENGINEERING — DNA COMPARTILHADO (identico v44) ═══

    def feature_engineering_expand_all(self, dataframe: DataFrame, period: int, **kwargs) -> DataFrame:
        dataframe["%-rsi"]       = ta.RSI(dataframe, timeperiod=period)
        dataframe["%-rsi_fast"]  = ta.RSI(dataframe, timeperiod=max(2, period // 2))
        macd = ta.MACD(dataframe, fastperiod=period, slowperiod=period * 2, signalperiod=max(3, period // 3))
        dataframe["%-macd"]      = macd["macd"]      / (dataframe["close"] + 1e-9)
        dataframe["%-macdsig"]   = macd["macdsignal"] / (dataframe["close"] + 1e-9)
        dataframe["%-macdhist"]  = macd["macdhist"]   / (dataframe["close"] + 1e-9)
        bb = ta.BBANDS(dataframe, timeperiod=period, nbdevup=2.0, nbdevdn=2.0)
        dataframe["%-bb_width"]  = (bb["upperband"] - bb["lowerband"]) / (dataframe["close"] + 1e-9)
        dataframe["%-bb_pct"]    = (dataframe["close"] - bb["lowerband"]) / (bb["upperband"] - bb["lowerband"] + 1e-9)
        dataframe["%-atr"]       = ta.ATR(dataframe, timeperiod=period) / (dataframe["close"] + 1e-9)
        dataframe["%-adx"]       = ta.ADX(dataframe, timeperiod=period) / 100
        dataframe["%-plus_di"]   = ta.PLUS_DI(dataframe, timeperiod=period) / 100
        dataframe["%-minus_di"]  = ta.MINUS_DI(dataframe, timeperiod=period) / 100
        dataframe["%-ema"]       = ta.EMA(dataframe, timeperiod=period) / (dataframe["close"] + 1e-9)
        vol_mean = dataframe["volume"].rolling(period).mean()
        dataframe["%-vol_ratio"] = dataframe["volume"] / (vol_mean + 1e-9)
        dataframe["%-mom"]       = ta.MOM(dataframe, timeperiod=period) / (dataframe["close"] + 1e-9)
        dataframe["%-cci"]       = ta.CCI(dataframe, timeperiod=period) / 200
        dataframe["%-willr"]     = ta.WILLR(dataframe, timeperiod=period) / -100
        return dataframe

    def feature_engineering_expand_basic(self, dataframe: DataFrame, **kwargs) -> DataFrame:
        for n in [1, 2, 3, 5, 8, 13]:
            dataframe[f"%-pct_{{n}}"] = dataframe["close"].pct_change(n)
        dataframe["%-body"]          = (dataframe["close"] - dataframe["open"]) / (dataframe["close"] + 1e-9)
        dataframe["%-candle_range"]  = (dataframe["high"] - dataframe["low"]) / (dataframe["close"] + 1e-9)
        hl = dataframe["high"] - dataframe["low"] + 1e-9
        dataframe["%-buy_pressure"]  = (dataframe["close"] - dataframe["low"]) / hl
        dataframe["%-sell_pressure"] = (dataframe["high"] - dataframe["close"]) / hl
        dataframe["%-vol_spike"]     = dataframe["volume"] / (dataframe["volume"].rolling(50).mean() + 1e-9)
        for p in [9, 21, 50, 200]:
            ema = ta.EMA(dataframe, timeperiod=p)
            dataframe[f"%-dist_ema{{p}}"] = (dataframe["close"] - ema) / (ema + 1e-9)
        ema9  = ta.EMA(dataframe, timeperiod=9)
        ema21 = ta.EMA(dataframe, timeperiod=21)
        ema50 = ta.EMA(dataframe, timeperiod=50)
        dataframe["%-trend_bull"]  = ((ema9 > ema21) & (ema21 > ema50)).astype(float)
        dataframe["%-trend_bear"]  = ((ema9 < ema21) & (ema21 < ema50)).astype(float)
        dataframe["%-macro_bull"]  = (dataframe["close"] > ta.EMA(dataframe, timeperiod=200)).astype(float)
        dataframe["%-macro_bear"]  = (dataframe["close"] < ta.EMA(dataframe, timeperiod=200)).astype(float)
        dataframe["%-accel"]       = dataframe["close"].pct_change().diff()
        return dataframe

    def feature_engineering_standard(self, dataframe: DataFrame, **kwargs) -> DataFrame:
        dataframe["%-hour"]     = dataframe["date"].dt.hour / 23
        dataframe["%-day_week"] = dataframe["date"].dt.dayofweek / 6
        dataframe["%-spread"]   = (dataframe["high"] - dataframe["low"]) / (dataframe["open"] + 1e-9)
        return dataframe

    def set_freqai_targets(self, dataframe: DataFrame, **kwargs) -> DataFrame:
        n = 6
        future_high = dataframe["high"].rolling(n).max().shift(-n)
        future_low  = dataframe["low"].rolling(n).min().shift(-n)
        dataframe["&-s_up_or_down"] = np.where(
            future_high > dataframe["close"] * 1.010, "long",
            np.where(future_low < dataframe["close"] * 0.990, "short", "neutral")
        )
        return dataframe

    # ═══ INDICADORES TÉCNICOS ═══

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        for p in [9, 21, 50, 100, 200]:
            dataframe[f"ema{{p}}"] = ta.EMA(dataframe, timeperiod=p)
        dataframe["ema9_prev2"]  = dataframe["ema9"].shift(2)
        dataframe["ema21_prev2"] = dataframe["ema21"].shift(2)
        dataframe["adx"]      = ta.ADX(dataframe, timeperiod=14)
        dataframe["plus_di"]  = ta.PLUS_DI(dataframe, timeperiod=14)
        dataframe["minus_di"] = ta.MINUS_DI(dataframe, timeperiod=14)
        dataframe["rsi"]      = ta.RSI(dataframe, timeperiod=14)
        dataframe["rsi_fast"] = ta.RSI(dataframe, timeperiod=7)
        macd = ta.MACD(dataframe, fastperiod=12, slowperiod=26, signalperiod=9)
        dataframe["macd_hist"]      = macd["macdhist"]
        dataframe["macd_hist_prev"] = dataframe["macd_hist"].shift(1)
        bb = ta.BBANDS(dataframe, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        dataframe["bb_upper"] = bb["upperband"]
        dataframe["bb_lower"] = bb["lowerband"]
        dataframe["bb_mid"]   = bb["middleband"]
        dataframe["bb_width"] = (bb["upperband"] - bb["lowerband"]) / (bb["middleband"] + 1e-9)
        dataframe["bb_pct"]   = (dataframe["close"] - bb["lowerband"]) / (bb["upperband"] - bb["lowerband"] + 1e-9)
        dataframe["atr"]     = ta.ATR(dataframe, timeperiod=14)
        dataframe["atr_pct"] = dataframe["atr"] / (dataframe["close"] + 1e-9)
        dataframe["vol_ma20"]  = dataframe["volume"].rolling(20).mean()
        dataframe["vol_ratio"] = dataframe["volume"] / (dataframe["vol_ma20"] + 1e-9)
        dataframe["mom_3"] = dataframe["close"].pct_change(3)
        dataframe["mom_5"] = dataframe["close"].pct_change(5)
        dataframe["is_green"]   = (dataframe["close"] > dataframe["open"]).astype(int)
        dataframe["is_red"]     = (dataframe["close"] < dataframe["open"]).astype(int)
        dataframe["body_pct"]   = abs(dataframe["close"] - dataframe["open"]) / (dataframe["high"] - dataframe["low"] + 1e-9)
        dataframe["ema9_rising"]   = (dataframe["ema9"]  > dataframe["ema9_prev2"]).astype(int)
        dataframe["ema9_falling"]  = (dataframe["ema9"]  < dataframe["ema9_prev2"]).astype(int)
        dataframe["ema21_rising"]  = (dataframe["ema21"] > dataframe["ema21_prev2"]).astype(int)
        dataframe["ema21_falling"] = (dataframe["ema21"] < dataframe["ema21_prev2"]).astype(int)
        dataframe["trend_bull"] = ((dataframe["ema9"] > dataframe["ema21"]) & (dataframe["ema21"] > dataframe["ema50"])).astype(int)
        dataframe["trend_bear"] = ((dataframe["ema9"] < dataframe["ema21"]) & (dataframe["ema21"] < dataframe["ema50"])).astype(int)
        dataframe["macro_bull"] = (dataframe["close"] > dataframe["ema200"]).astype(int)
        dataframe["macro_bear"] = (dataframe["close"] < dataframe["ema200"]).astype(int)
        dataframe["regime_trending"] = ((dataframe["adx"] > self.ADX_TREND_MIN) & (dataframe["bb_width"] > self.BB_WIDTH_TREND_MIN)).astype(int)
        dataframe["regime_ranging"]  = ((dataframe["adx"] < self.ADX_TREND_MIN + 2) & (dataframe["bb_width"] < self.BB_WIDTH_RANGE_MAX)).astype(int)
        bb_width_ma = dataframe["bb_width"].rolling(50).mean()
        dataframe["bb_squeeze"] = ((dataframe["bb_width"] < bb_width_ma * self.BB_SQUEEZE_RATIO) & (dataframe["vol_ratio"] < 0.9)).astype(int)
        dataframe = self.freqai.start(dataframe, metadata, self)
        return dataframe

    # ═══ ENTRADAS ═══

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        trend_long = (
            (dataframe["regime_trending"] == 1) & (dataframe["trend_bull"] == 1) &
            (dataframe["ema9_rising"] == 1) &
            (dataframe["rsi"].between(self.RSI_LONG_MIN, self.RSI_LONG_MAX)) &
            (dataframe["close"] > dataframe["ema9"]) &
            (dataframe["macd_hist"] > 0) & (dataframe["macd_hist"] > dataframe["macd_hist_prev"]) &
            (dataframe["plus_di"] > dataframe["minus_di"]) &
            (dataframe["vol_ratio"] > self.VOL_RATIO_MIN) & (dataframe["atr_pct"] > self.ATR_PCT_MIN)
        )
        trend_short = (
            (dataframe["regime_trending"] == 1) & (dataframe["trend_bear"] == 1) &
            (dataframe["ema9_falling"] == 1) &
            (dataframe["rsi"].between(self.RSI_SHORT_MIN, self.RSI_SHORT_MAX)) &
            (dataframe["close"] < dataframe["ema9"]) &
            (dataframe["macd_hist"] < 0) & (dataframe["macd_hist"] < dataframe["macd_hist_prev"]) &
            (dataframe["minus_di"] > dataframe["plus_di"]) &
            (dataframe["vol_ratio"] > self.VOL_RATIO_MIN) & (dataframe["atr_pct"] > self.ATR_PCT_MIN)
        )
        range_long = (
            (dataframe["regime_ranging"] == 1) & (dataframe["bb_pct"] < 0.12) &
            (dataframe["rsi_fast"] < self.RSI_RANGE_LONG_MAX) &
            (dataframe["close"] <= dataframe["bb_lower"] * 1.005) &
            (dataframe["vol_ratio"] > self.VOL_RATIO_RANGE) & (dataframe["macro_bull"] == 1)
        )
        range_short = (
            (dataframe["regime_ranging"] == 1) & (dataframe["bb_pct"] > 0.88) &
            (dataframe["rsi_fast"] > self.RSI_RANGE_SHORT_MIN) &
            (dataframe["close"] >= dataframe["bb_upper"] * 0.995) &
            (dataframe["vol_ratio"] > self.VOL_RATIO_RANGE) & (dataframe["macro_bear"] == 1)
        )
        breakout_long = (
            (dataframe["bb_squeeze"].shift(1) == 1) & (dataframe["close"] > dataframe["bb_upper"]) &
            (dataframe["vol_ratio"] > 1.4) & (dataframe["is_green"] == 1) &
            (dataframe["body_pct"] > 0.5) & (dataframe["mom_3"] > 0.006) & (dataframe["macro_bull"] == 1)
        )
        breakout_short = (
            (dataframe["bb_squeeze"].shift(1) == 1) & (dataframe["close"] < dataframe["bb_lower"]) &
            (dataframe["vol_ratio"] > 1.4) & (dataframe["is_red"] == 1) &
            (dataframe["body_pct"] > 0.5) & (dataframe["mom_3"] < -0.006) & (dataframe["macro_bear"] == 1)
        )
        strong_long = (
            (dataframe["adx"] > self.ADX_STRONG_MIN) & (dataframe["trend_bull"] == 1) &
            (dataframe["ema9_rising"] == 1) & (dataframe["ema21_rising"] == 1) &
            (dataframe["plus_di"] > dataframe["minus_di"] + self.DI_GAP_STRONG) &
            (dataframe["rsi"].between(self.RSI_LONG_MIN + 4, self.RSI_LONG_MAX - 2)) &
            (dataframe["macd_hist"] > dataframe["macd_hist_prev"]) & (dataframe["macro_bull"] == 1)
        )
        strong_short = (
            (dataframe["adx"] > self.ADX_STRONG_MIN) & (dataframe["trend_bear"] == 1) &
            (dataframe["ema9_falling"] == 1) & (dataframe["ema21_falling"] == 1) &
            (dataframe["minus_di"] > dataframe["plus_di"] + self.DI_GAP_STRONG) &
            (dataframe["rsi"].between(self.RSI_SHORT_MIN + 2, self.RSI_SHORT_MAX - 4)) &
            (dataframe["macd_hist"] < dataframe["macd_hist_prev"]) & (dataframe["macro_bear"] == 1)
        )
        all_long  = trend_long  | range_long  | breakout_long  | strong_long
        all_short = trend_short | range_short | breakout_short | strong_short
        prob_long_col  = "&-s_up_or_down_&_long_probability"
        prob_short_col = "&-s_up_or_down_&_short_probability"
        has_freqai = "do_predict" in dataframe.columns
        if has_freqai:
            ml_ready = dataframe["do_predict"] >= 0
            if prob_long_col in dataframe.columns:
                ml_long  = ml_ready & (dataframe["&-s_up_or_down"] == "long")  & (dataframe[prob_long_col]  > self.FREQAI_THRESHOLD)
                ml_short = ml_ready & (dataframe["&-s_up_or_down"] == "short") & (dataframe[prob_short_col] > self.FREQAI_THRESHOLD)
            else:
                ml_long  = ml_ready & (dataframe["&-s_up_or_down"] == "long")
                ml_short = ml_ready & (dataframe["&-s_up_or_down"] == "short")
            final_long  = all_long  & (ml_long  | ~ml_ready)
            final_short = all_short & (ml_short | ~ml_ready)
        else:
            final_long  = all_long
            final_short = all_short
        dataframe.loc[final_long  & range_long,    ["enter_long",  "enter_tag"]] = (1, "range_long")
        dataframe.loc[final_long  & breakout_long, ["enter_long",  "enter_tag"]] = (1, "breakout_long")
        dataframe.loc[final_long  & trend_long,    ["enter_long",  "enter_tag"]] = (1, "trend_long")
        dataframe.loc[final_long  & strong_long,   ["enter_long",  "enter_tag"]] = (1, "strong_long")
        dataframe.loc[final_short & range_short,    ["enter_short", "enter_tag"]] = (1, "range_short")
        dataframe.loc[final_short & breakout_short, ["enter_short", "enter_tag"]] = (1, "breakout_short")
        dataframe.loc[final_short & trend_short,    ["enter_short", "enter_tag"]] = (1, "trend_short")
        dataframe.loc[final_short & strong_short,   ["enter_short", "enter_tag"]] = (1, "strong_short")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def custom_exit(self, pair: str, trade: Trade, current_time: datetime,
                    current_rate: float, current_profit: float, **kwargs):
        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe is None or len(dataframe) < 2:
            return None
        last    = dataframe.iloc[-1]
        duracao = (current_time - trade.open_date_utc).total_seconds()
        tag     = trade.enter_tag or ""
        if "range" in tag:
            if trade.is_short:
                if current_profit > 0.005 and last["close"] < last["bb_mid"]: return "range_short_mid"
                if current_profit > self.RANGE_TP: return "range_short_tp"
            else:
                if current_profit > 0.005 and last["close"] > last["bb_mid"]: return "range_long_mid"
                if current_profit > self.RANGE_TP: return "range_long_tp"
        if "breakout" in tag:
            if trade.is_short and current_profit > self.BREAKOUT_TP: return "breakout_short_tp"
            if not trade.is_short and current_profit > self.BREAKOUT_TP: return "breakout_long_tp"
        if "strong" in tag:
            if trade.is_short:
                if last["regime_ranging"] == 1 and current_profit > 0.010: return "short_regime_change"
                if current_profit > self.STRONG_TP: return "strong_short_tp"
            else:
                if last["regime_ranging"] == 1 and current_profit > 0.010: return "long_regime_change"
                if current_profit > self.STRONG_TP: return "strong_long_tp"
        elif "trend" in tag:
            if trade.is_short:
                if last["regime_ranging"] == 1 and current_profit > 0.010: return "short_regime_change"
                if current_profit > self.TREND_TP: return "trend_short_tp"
            else:
                if last["regime_ranging"] == 1 and current_profit > 0.010: return "long_regime_change"
                if current_profit > self.TREND_TP: return "trend_long_tp"
        if current_profit < -0.022 and duracao > 600: return "timeout_loss"
        if duracao > self.MAX_DURATION: return "max_time"
        return None

    def custom_stake_amount(self, current_time, current_rate: float,
                            proposed_stake: float, min_stake: float,
                            max_stake: float, leverage: float,
                            entry_tag: str, side: str, **kwargs) -> float:
        try:
            stake = self.wallets.get_available_capital() * 0.01
            return max(min_stake, min(stake, max_stake))
        except:
            return proposed_stake

    def leverage(self, pair: str, current_time, current_rate: float,
                 proposed_leverage: float, max_leverage: float,
                 entry_tag, side: str, **kwargs) -> float:
        return min(10.0, max_leverage)
'''


def load_tasks():
    with open(TASKS_FILE, "r") as f:
        return json.load(f)


def save_tasks(data):
    with open(TASKS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def get_next_version(tasks_data):
    return tasks_data["meta"]["last_version"] + 1


def random_params():
    """Gera um conjunto aleatório de parâmetros do espaço de busca."""
    p = {k: random.choice(v) for k, v in PARAM_SPACE.items()}
    # Garante consistência de RSI
    while p["RSI_LONG_MAX"] - p["RSI_LONG_MIN"] < 15:
        p["RSI_LONG_MAX"] = random.choice(PARAM_SPACE["RSI_LONG_MAX"])
    while p["RSI_SHORT_MAX"] - p["RSI_SHORT_MIN"] < 15:
        p["RSI_SHORT_MAX"] = random.choice(PARAM_SPACE["RSI_SHORT_MAX"])
    # ADX_TREND_MIN < ADX_STRONG_MIN
    while p["ADX_STRONG_MIN"] <= p["ADX_TREND_MIN"]:
        p["ADX_STRONG_MIN"] = random.choice(PARAM_SPACE["ADX_STRONG_MIN"])
    # STRONG_TP >= TREND_TP >= BREAKOUT_TP >= RANGE_TP
    while p["TREND_TP"] < p["BREAKOUT_TP"]:
        p["TREND_TP"] = random.choice(PARAM_SPACE["TREND_TP"])
    while p["STRONG_TP"] < p["TREND_TP"]:
        p["STRONG_TP"] = random.choice(PARAM_SPACE["STRONG_TP"])
    return p


def generate_strategies(count=10, start_version=None):
    """Gera `count` novas estratégias e registra as tasks."""
    tasks_data = load_tasks()
    current_v  = start_version or get_next_version(tasks_data)
    created    = []

    for i in range(count):
        v      = current_v + i
        params = random_params()
        params_summary = ", ".join(f"{k}={v2}" for k, v2 in list(params.items())[:5]) + "..."

        code = TEMPLATE.format(
            version=v,
            params_summary=params_summary,
            **params
        )

        filepath = os.path.join(STRATEGIES_DIR, f"CacadorDeTendencias_v{v}.py")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code)

        task = {
            "version": v,
            "strategy": f"CacadorDeTendencias_v{v}",
            "status": "pending",
            "params": params,
            "created_at": datetime.now().isoformat()
        }
        tasks_data["tasks"].append(task)
        created.append(f"CacadorDeTendencias_v{v}")
        print(f"  [OK] Criada: CacadorDeTendencias_v{v}")

    tasks_data["meta"]["last_version"] = current_v + count - 1
    tasks_data["meta"]["status"] = "pronto_para_backtest"
    save_tasks(tasks_data)

    print(f"\nTotal criadas: {len(created)}")
    return created


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Gerador de estratégias v44+")
    parser.add_argument("--count", type=int, default=10, help="Quantas estratégias gerar")
    parser.add_argument("--start", type=int, default=None, help="Versão inicial (padrão: continua do último)")
    args = parser.parse_args()

    print(f"Gerando {args.count} estratégias...")
    generate_strategies(count=args.count, start_version=args.start)
