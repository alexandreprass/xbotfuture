"""
adaptive_generator.py
Gera variacoes do AdaptiveHunter - estrategia adaptativa com scoring de entrada
e exits dinamicos baseados em ATR. Reutiliza o MESMO identifier FreqAI (modelo_12m_v3).

DIFERENCAS vs CacadorDeTendencias:
  1. SCORING SYSTEM: acumula pontos de evidencia ao inves de filtros rigidos
  2. EXITS ATR-DINAMICOS: TP e SL adaptam a volatilidade atual
  3. DETECCAO DE REGIME: trend / range / volatile com comportamento diferente
  4. CRASH/PUMP OVERRIDE: entra direto em movimentos extremos
  5. TRAILING STOP: via custom_stoploss com ATR

USO:
  python adaptive_generator.py --count 30
  python adaptive_generator.py --count 10 --start 100
"""

import os
import json
import random
from datetime import datetime

BASE_DIR       = r"C:\freqtrade-bot"
STRATEGIES_DIR = os.path.join(BASE_DIR, "user_data", "strategies")
TASKS_FILE     = os.path.join(BASE_DIR, "agentes", "tasks.json")

# ─── ESPACO DE BUSCA ────────────────────────────────────────────────────────
PARAM_SPACE = {
    # Scoring
    "ENTRY_THRESHOLD":  [3, 4, 5],
    "ML_SCORE":         [2, 3],
    "FREQAI_THRESHOLD": [0.48, 0.50, 0.52, 0.55],
    # Exits ATR-dinamicos
    "ATR_TP_TREND":     [2.0, 2.5, 3.0, 3.5, 4.0, 5.0],
    "ATR_TP_RANGE":     [1.0, 1.2, 1.5, 2.0],
    "ATR_TP_VOLATILE":  [3.0, 4.0, 5.0, 6.0, 8.0],
    "TRAIL_ATR_MULT":   [1.0, 1.5, 2.0, 2.5],
    "QUICK_TP":         [0.003, 0.004, 0.005, 0.006, 0.008],
    # Regime detection
    "ADX_TREND_TH":     [18, 20, 22, 25],
    "VOL_SPIKE_TH":     [1.5, 1.8, 2.0, 2.5],
    "ATR_SPIKE_TH":     [1.3, 1.5, 1.8, 2.0],
    # Risk
    "stoploss":         [-0.02, -0.025, -0.03, -0.035, -0.04],
    "MAX_HOLD":         [18, 24, 36, 48, 72],
    "LEVERAGE":         [3, 5, 7],
}


# ─── TEMPLATE DA ESTRATEGIA ────────────────────────────────────────────────
TEMPLATE = '''from freqtrade.strategy import IStrategy
from freqtrade.persistence import Trade
import talib.abstract as ta
import numpy as np
from pandas import DataFrame
from datetime import datetime


class AdaptiveHunter_v{version}(IStrategy):
    """
    v{version} - AdaptiveHunter (scoring + ATR-dynamic exits)
    Params: {params_summary}
    FreqAI: modelo_12m_v3 (reutiliza cache)
    """

    INTERFACE_VERSION = 3
    can_short: bool = True
    timeframe = "5m"

    # === SCORING DE ENTRADA ===
    ENTRY_THRESHOLD = {ENTRY_THRESHOLD}
    ML_SCORE        = {ML_SCORE}
    FREQAI_THRESHOLD = {FREQAI_THRESHOLD}

    # === EXITS ATR-DINAMICOS ===
    ATR_TP_TREND    = {ATR_TP_TREND}
    ATR_TP_RANGE    = {ATR_TP_RANGE}
    ATR_TP_VOLATILE = {ATR_TP_VOLATILE}
    TRAIL_ATR_MULT  = {TRAIL_ATR_MULT}
    QUICK_TP        = {QUICK_TP}

    # === DETECCAO DE REGIME ===
    ADX_TREND_TH  = {ADX_TREND_TH}
    VOL_SPIKE_TH  = {VOL_SPIKE_TH}
    ATR_SPIKE_TH  = {ATR_SPIKE_TH}

    # === RISK ===
    stoploss = {stoploss}
    use_custom_stoploss = True
    trailing_stop = False
    minimal_roi = {{"0": 0.99}}
    MAX_HOLD  = {MAX_HOLD}
    LEVERAGE  = {LEVERAGE}

    use_exit_signal = False
    process_only_new_candles = True
    startup_candle_count: int = 210

    # ═══ FEATURE ENGINEERING — IDENTICO AO CACADOR (reutiliza modelo) ═══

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

    # ═══ INDICADORES ═══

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
        dataframe["atr_pct_ma50"] = dataframe["atr_pct"].rolling(50).mean()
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
        # Regime detection
        dataframe["regime_trend"] = (dataframe["adx"] > self.ADX_TREND_TH).astype(int)
        dataframe["regime_volatile"] = (
            (dataframe["vol_ratio"] > self.VOL_SPIKE_TH) |
            (dataframe["atr_pct"] > dataframe["atr_pct_ma50"] * self.ATR_SPIKE_TH)
        ).astype(int)
        dataframe["regime_range"] = (
            (dataframe["regime_trend"] == 0) & (dataframe["regime_volatile"] == 0)
        ).astype(int)
        # FreqAI
        dataframe = self.freqai.start(dataframe, metadata, self)
        return dataframe

    # ═══ ENTRADAS — SISTEMA DE SCORING ═══

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        import pandas as pd
        score_long  = pd.Series(0.0, index=dataframe.index)
        score_short = pd.Series(0.0, index=dataframe.index)

        # 1. ML Signal (ML_SCORE pontos)
        has_freqai = "do_predict" in dataframe.columns
        if has_freqai:
            prob_long_col  = "&-s_up_or_down_&_long_probability"
            prob_short_col = "&-s_up_or_down_&_short_probability"
            ml_ready = dataframe["do_predict"] >= 0
            if prob_long_col in dataframe.columns:
                ml_long  = ml_ready & (dataframe["&-s_up_or_down"] == "long")  & (dataframe[prob_long_col]  > self.FREQAI_THRESHOLD)
                ml_short = ml_ready & (dataframe["&-s_up_or_down"] == "short") & (dataframe[prob_short_col] > self.FREQAI_THRESHOLD)
            else:
                ml_long  = ml_ready & (dataframe["&-s_up_or_down"] == "long")
                ml_short = ml_ready & (dataframe["&-s_up_or_down"] == "short")
            score_long  += ml_long.astype(float) * self.ML_SCORE
            score_short += ml_short.astype(float) * self.ML_SCORE

        # 2. Trend alignment (1 ponto)
        score_long  += dataframe["trend_bull"].astype(float)
        score_short += dataframe["trend_bear"].astype(float)

        # 3. Momentum (1 ponto)
        mom_bull = ((dataframe["macd_hist"] > 0) & (dataframe["macd_hist"] > dataframe["macd_hist_prev"])).astype(float)
        mom_bear = ((dataframe["macd_hist"] < 0) & (dataframe["macd_hist"] < dataframe["macd_hist_prev"])).astype(float)
        score_long  += mom_bull
        score_short += mom_bear

        # 4. Volume (1 ponto)
        vol_ok = (dataframe["vol_ratio"] > 0.7).astype(float)
        score_long  += vol_ok
        score_short += vol_ok

        # 5. Price structure (1 ponto)
        score_long  += (dataframe["close"] > dataframe["ema9"]).astype(float)
        score_short += (dataframe["close"] < dataframe["ema9"]).astype(float)

        # Entrar quando score >= threshold
        enter_long  = score_long >= self.ENTRY_THRESHOLD
        enter_short = score_short >= self.ENTRY_THRESHOLD

        # CRASH/PUMP override (bypassa scoring para movimentos extremos)
        crash = (
            (dataframe["atr_pct"] > dataframe["atr_pct_ma50"] * self.ATR_SPIKE_TH) &
            (dataframe["mom_3"] < -0.015) &
            (dataframe["vol_ratio"] > self.VOL_SPIKE_TH) &
            (dataframe["is_red"] == 1)
        )
        pump = (
            (dataframe["atr_pct"] > dataframe["atr_pct_ma50"] * self.ATR_SPIKE_TH) &
            (dataframe["mom_3"] > 0.015) &
            (dataframe["vol_ratio"] > self.VOL_SPIKE_TH) &
            (dataframe["is_green"] == 1)
        )

        # Tags por regime
        trend_l   = enter_long  & (dataframe["regime_trend"] == 1) & (dataframe["trend_bull"] == 1)
        trend_s   = enter_short & (dataframe["regime_trend"] == 1) & (dataframe["trend_bear"] == 1)
        range_l   = enter_long  & (dataframe["regime_range"] == 1) & (dataframe["bb_pct"] < 0.3)
        range_s   = enter_short & (dataframe["regime_range"] == 1) & (dataframe["bb_pct"] > 0.7)
        vol_l     = enter_long  & (dataframe["regime_volatile"] == 1) & ~trend_l & ~range_l
        vol_s     = enter_short & (dataframe["regime_volatile"] == 1) & ~trend_s & ~range_s
        neutral_l = enter_long  & ~trend_l & ~range_l & ~vol_l
        neutral_s = enter_short & ~trend_s & ~range_s & ~vol_s

        # Aplica entradas (tags posteriores sobrepoem anteriores)
        dataframe.loc[neutral_l, ["enter_long",  "enter_tag"]] = (1, "neutral_long")
        dataframe.loc[range_l,   ["enter_long",  "enter_tag"]] = (1, "range_long")
        dataframe.loc[vol_l,     ["enter_long",  "enter_tag"]] = (1, "volatile_long")
        dataframe.loc[trend_l,   ["enter_long",  "enter_tag"]] = (1, "trend_long")
        dataframe.loc[pump,      ["enter_long",  "enter_tag"]] = (1, "pump_long")
        dataframe.loc[neutral_s, ["enter_short", "enter_tag"]] = (1, "neutral_short")
        dataframe.loc[range_s,   ["enter_short", "enter_tag"]] = (1, "range_short")
        dataframe.loc[vol_s,     ["enter_short", "enter_tag"]] = (1, "volatile_short")
        dataframe.loc[trend_s,   ["enter_short", "enter_tag"]] = (1, "trend_short")
        dataframe.loc[crash,     ["enter_short", "enter_tag"]] = (1, "crash_short")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    # ═══ CUSTOM STOPLOSS — TRAILING ATR ═══

    def custom_stoploss(self, pair: str, trade: Trade, current_time: datetime,
                        current_rate: float, current_profit: float, **kwargs) -> float:
        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe is None or len(dataframe) < 1:
            return self.stoploss
        atr_pct = dataframe.iloc[-1].get("atr_pct", 0.005)
        dynamic_sl = -(atr_pct * self.TRAIL_ATR_MULT)
        return max(self.stoploss, dynamic_sl)

    # ═══ CUSTOM EXIT — ATR-DINAMICO ═══

    def custom_exit(self, pair: str, trade: Trade, current_time: datetime,
                    current_rate: float, current_profit: float, **kwargs):
        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe is None or len(dataframe) < 2:
            return None
        last    = dataframe.iloc[-1]
        atr_pct = last.get("atr_pct", 0.005)
        dur     = (current_time - trade.open_date_utc).total_seconds() / 300
        tag     = trade.enter_tag or ""

        # TP dinamico por tipo de entrada + regime atual
        if "volatile" in tag or "crash" in tag or "pump" in tag:
            tp = atr_pct * self.ATR_TP_VOLATILE
        elif "trend" in tag:
            tp = atr_pct * self.ATR_TP_TREND
        elif "range" in tag:
            tp = atr_pct * self.ATR_TP_RANGE
        else:
            tp = atr_pct * self.ATR_TP_TREND

        if current_profit >= tp:
            return f"{{tag}}_tp"

        # Quick profit para range
        if "range" in tag and current_profit >= self.QUICK_TP:
            if (not trade.is_short and last["close"] > last["bb_mid"]) or \\
               (trade.is_short and last["close"] < last["bb_mid"]):
                return "range_mid_tp"
            if current_profit >= self.QUICK_TP * 2:
                return "quick_tp"

        # Time decay: expectativas diminuem com o tempo
        if dur > 12 and current_profit > 0.002:
            decay = max(0.25, 1.0 - (dur / self.MAX_HOLD))
            if current_profit >= tp * decay:
                return "decay_tp"

        # Regime change: trend → range com lucro
        if ("trend" in tag or "volatile" in tag) and last.get("regime_range", 0) == 1:
            if current_profit > 0.003:
                return "regime_change_tp"

        # Duracao maxima
        if dur >= self.MAX_HOLD:
            return "max_time_profit" if current_profit > 0 else "max_time_exit"

        return None

    # ═══ RISK: 1% POR ENTRADA (IMUTAVEL) ═══

    def custom_stake_amount(self, current_time, current_rate: float,
                            proposed_stake: float, min_stake: float,
                            max_stake: float, leverage: float,
                            entry_tag: str, side: str, **kwargs) -> float:
        try:
            stake = self.wallets.get_available_capital() * 0.01
            return max(min_stake, min(stake, max_stake))
        except Exception:
            return proposed_stake

    def leverage(self, pair: str, current_time, current_rate: float,
                 proposed_leverage: float, max_leverage: float,
                 entry_tag, side: str, **kwargs) -> float:
        return min(float(self.LEVERAGE), max_leverage)
'''


# ─── FUNCOES DE GERACAO ─────────────────────────────────────────────────────

def load_tasks():
    with open(TASKS_FILE, "r") as f:
        return json.load(f)


def save_tasks(data):
    with open(TASKS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def get_next_version(tasks_data):
    return tasks_data["meta"]["last_version"] + 1


def random_params():
    """Gera um conjunto aleatorio de parametros do espaco de busca."""
    p = {k: random.choice(v) for k, v in PARAM_SPACE.items()}
    # Consistencia: ATR_TP_VOLATILE >= ATR_TP_TREND >= ATR_TP_RANGE
    while p["ATR_TP_TREND"] < p["ATR_TP_RANGE"]:
        p["ATR_TP_TREND"] = random.choice(PARAM_SPACE["ATR_TP_TREND"])
    while p["ATR_TP_VOLATILE"] < p["ATR_TP_TREND"]:
        p["ATR_TP_VOLATILE"] = random.choice(PARAM_SPACE["ATR_TP_VOLATILE"])
    # Se ML_SCORE=3, threshold minimo 4 (precisa ML + 1 tecnico)
    # Se ML_SCORE=2, pode ser 3 (ML + 1 tecnico)
    if p["ML_SCORE"] == 3 and p["ENTRY_THRESHOLD"] < 4:
        p["ENTRY_THRESHOLD"] = 4
    if p["ML_SCORE"] == 2 and p["ENTRY_THRESHOLD"] < 3:
        p["ENTRY_THRESHOLD"] = 3
    return p


def generate_strategies(count=30, start_version=None):
    """Gera `count` novas estrategias AdaptiveHunter e registra as tasks."""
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

        filepath = os.path.join(STRATEGIES_DIR, f"AdaptiveHunter_v{v}.py")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code)

        task = {
            "version": v,
            "strategy": f"AdaptiveHunter_v{v}",
            "status": "pending",
            "params": params,
            "created_at": datetime.now().isoformat()
        }
        tasks_data["tasks"].append(task)
        created.append(f"AdaptiveHunter_v{v}")
        print(f"  [OK] Criada: AdaptiveHunter_v{v}")

    tasks_data["meta"]["last_version"] = current_v + count - 1
    tasks_data["meta"]["status"] = "pronto_para_backtest"
    save_tasks(tasks_data)

    print(f"\nTotal criadas: {len(created)}")
    return created


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Gerador de estrategias AdaptiveHunter")
    parser.add_argument("--count", type=int, default=30, help="Quantas estrategias gerar")
    parser.add_argument("--start", type=int, default=None, help="Versao inicial")
    args = parser.parse_args()

    print(f"Gerando {args.count} estrategias AdaptiveHunter...")
    generate_strategies(count=args.count, start_version=args.start)
