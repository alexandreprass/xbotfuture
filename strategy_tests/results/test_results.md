# HFTBrain Strategy Optimization Results
Started: 2026-02-27
Target: 10% monthly profit
Config: config_hft_fast.json (20 pairs Binance Futures)
Timeframe: 5m with 15m context
Market condition: Nov 2025 = -20.85% (bear)

============================================================
ROUND 1 - 2026-02-27 (30 strategies, 3 agents)
============================================================

--- Agent 1 (v1-v10) ---
HFTBrain_v1  = -19.98% | 1520 trades | WR: 13.6% | dur: 0:06
HFTBrain_v2  = -48.90% | 4401 trades | WR: 11.4% | dur: 0:03
HFTBrain_v3  = -3.61%  | 357 trades  | WR: 23.8% | dur: 0:10
HFTBrain_v4  = -16.07% | 2751 trades | WR: 32.1% | dur: 0:14
HFTBrain_v5  = -2.61%  | 178 trades  | WR: 16.9% | dur: 0:05
HFTBrain_v6  = -5.36%  | 294 trades  | WR: 13.3% | dur: 0:03
HFTBrain_v7  = -8.18%  | 1020 trades | WR: 19.3% | dur: 0:08
HFTBrain_v8  = -6.30%  | 450 trades  | WR: 2.0%  | dur: 0:00
HFTBrain_v9  = -2.82%  | 144 trades  | WR: 4.9%  | dur: 0:01
HFTBrain_v10 = -8.79%  | 802 trades  | WR: 15.7% | dur: 0:07

--- Agent 2 (v11-v20) ---
HFTBrain_v11 = -3.74%  | 181 trades  | WR: 5.5%  | dur: 0:02
HFTBrain_v12 = -17.33% | 1664 trades | WR: 17.4% | dur: 0:11
HFTBrain_v13 = -4.61%  | 366 trades  | WR: 21.9% | dur: 0:06
HFTBrain_v14 = -4.25%  | 342 trades  | WR: 8.5%  | dur: 0:02
HFTBrain_v15 = -10.92% | 564 trades  | WR: 4.8%  | dur: 0:01
HFTBrain_v16 = -11.69% | 1743 trades | WR: 28.7% | dur: 0:11
HFTBrain_v17 = -3.69%  | 184 trades  | WR: 2.2%  | dur: 0:01
HFTBrain_v18 = -42.16% | 3312 trades | WR: 11.4% | dur: 0:04
HFTBrain_v19 = -1.87%  | 155 trades  | WR: 14.8% | dur: 0:03
HFTBrain_v20 = -12.59% | 1339 trades | WR: 16.4% | dur: 0:05

--- Agent 3 (v21-v30) ---
HFTBrain_v21 = -11.68% | 1594 trades | WR: 24.8% | dur: 0:14
HFTBrain_v22 = -16.73% | 1241 trades | WR: 17.6% | dur: 0:08
HFTBrain_v23 = -7.20%  | 501 trades  | WR: 10.4% | dur: 0:02
HFTBrain_v24 = -13.19% | 1836 trades | WR: 21.7% | dur: 0:08
HFTBrain_v25 = -11.82% | 727 trades  | WR: 4.3%  | dur: 0:01
HFTBrain_v26 = -2.41%  | 127 trades  | WR: 3.9%  | dur: 0:02
HFTBrain_v27 = -2.50%  | 128 trades  | WR: 0.8%  | dur: 0:00
HFTBrain_v28 = -8.21%  | 562 trades  | WR: 10.3% | dur: 0:02
HFTBrain_v29 = -2.74%  | 126 trades  | WR: 5.6%  | dur: 0:01
HFTBrain_v30 = -3.04%  | 161 trades  | WR: 1.2%  | dur: 0:00

============================================================
ROUND 1 RANKING (Top 10)
============================================================
1. HFTBrain_v19 = -1.87%  | 155 trades  | WR: 14.8%
2. HFTBrain_v26 = -2.41%  | 127 trades  | WR: 3.9%
3. HFTBrain_v27 = -2.50%  | 128 trades  | WR: 0.8%
4. HFTBrain_v5  = -2.61%  | 178 trades  | WR: 16.9%
5. HFTBrain_v29 = -2.74%  | 126 trades  | WR: 5.6%
6. HFTBrain_v9  = -2.82%  | 144 trades  | WR: 4.9%
7. HFTBrain_v30 = -3.04%  | 161 trades  | WR: 1.2%
8. HFTBrain_v3  = -3.61%  | 357 trades  | WR: 23.8%
9. HFTBrain_v17 = -3.69%  | 184 trades  | WR: 2.2%
10. HFTBrain_v11 = -3.74% | 181 trades  | WR: 5.5%

STATUS: Target NOT met (-1.87% best vs +10% target)
NOTE: Round 2 attempted by Codex AI failed (used --freqai-backtest-live-models incorrectly). Re-running below.

============================================================
ROUND 2 - 2026-02-27 (30 strategies, 3 agents)
BUG FIXES APPLIED: MIN_HOLD stoploss protection + trailing fix
Params narrowed: ENTRY 7-9, ML 0.8-1.5, LEV 2-3
Market: Nov 2025 = -20.85% (bear)
============================================================

--- Agent 1 (v31-v40) ---
HFTBrain_v31 = +0.54% ao mes |  87 operacoes | WR: 50.6% | DD: 0.73%
HFTBrain_v32 = -0.37% ao mes | 341 operacoes | WR: 48.7% | DD: 2.42%
HFTBrain_v33 = -0.87% ao mes | 260 operacoes | WR: 56.2% | DD: 1.64%
HFTBrain_v34 = -1.62% ao mes | 439 operacoes | WR: 53.3% | DD: 2.32%
HFTBrain_v35 = -3.98% ao mes | 590 operacoes | WR: 53.7% | DD: 4.45%
HFTBrain_v36 = -0.38% ao mes |  80 operacoes | WR: 51.2% | DD: 0.56%
HFTBrain_v37 = -2.85% ao mes | 560 operacoes | WR: 51.1% | DD: 3.92%
HFTBrain_v38 = -1.69% ao mes | 303 operacoes | WR: 49.8% | DD: 2.42%
HFTBrain_v39 = +0.21% ao mes | 105 operacoes | WR: 53.3% | DD: 0.95%
HFTBrain_v40 = +0.33% ao mes |  83 operacoes | WR: 55.4% | DD: 0.52%

--- Agent 2 (v41-v50) ---
HFTBrain_v41 = -2.04% ao mes | 321 operacoes | WR: 50.2%
HFTBrain_v42 = -1.05% ao mes | 303 operacoes | WR: 57.8%
HFTBrain_v43 = +0.46% ao mes |  87 operacoes | WR: 54.0% | DD: 0.77%
HFTBrain_v44 = -2.58% ao mes | 559 operacoes | WR: 58.5%
HFTBrain_v45 = +0.04% ao mes | 103 operacoes | WR: 53.4% | DD: 0.75%
HFTBrain_v46 = -3.03% ao mes | 554 operacoes | WR: 53.2%
HFTBrain_v47 = -0.56% ao mes | 284 operacoes | WR: 50.0%
HFTBrain_v48 = +0.28% ao mes |  82 operacoes | WR: 40.2% | DD: 0.78%
HFTBrain_v49 = -0.61% ao mes | 234 operacoes | WR: 47.0%
HFTBrain_v50 = -0.67% ao mes | 234 operacoes | WR: 50.0%

--- Agent 3 (v51-v60) ---
HFTBrain_v51 = -0.97% ao mes | 257 operacoes | WR: 51.0%
HFTBrain_v52 = -1.27% ao mes | 285 operacoes | WR: 50.2%
HFTBrain_v53 = -1.10% ao mes | 255 operacoes | WR: 55.7%
HFTBrain_v54 = -1.32% ao mes | 238 operacoes | WR: 51.7%
HFTBrain_v55 = +0.40% ao mes | 113 operacoes | WR: 55.8%
HFTBrain_v56 = +0.19% ao mes |  87 operacoes | WR: 48.3%
HFTBrain_v57 = -0.50% ao mes | 208 operacoes | WR: 58.7%
HFTBrain_v58 = +0.92% ao mes |  83 operacoes | WR: 54.2% | DD: 0.67%
HFTBrain_v59 = +0.01% ao mes |  90 operacoes | WR: 47.8%
HFTBrain_v60 = -0.38% ao mes | 361 operacoes | WR: 56.2%

============================================================
ROUND 2 RANKING (Top 10)
============================================================
1.  HFTBrain_v58 = +0.92% ao mes |  83 operacoes | WR: 54.2% | DD: 0.67% <<<< BEST
2.  HFTBrain_v31 = +0.54% ao mes |  87 operacoes | WR: 50.6% | DD: 0.73%
3.  HFTBrain_v43 = +0.46% ao mes |  87 operacoes | WR: 54.0% | DD: 0.77%
4.  HFTBrain_v55 = +0.40% ao mes | 113 operacoes | WR: 55.8%
5.  HFTBrain_v40 = +0.33% ao mes |  83 operacoes | WR: 55.4% | DD: 0.52%
6.  HFTBrain_v48 = +0.28% ao mes |  82 operacoes | WR: 40.2% | DD: 0.78%
7.  HFTBrain_v39 = +0.21% ao mes | 105 operacoes | WR: 53.3% | DD: 0.95%
8.  HFTBrain_v56 = +0.19% ao mes |  87 operacoes | WR: 48.3%
9.  HFTBrain_v45 = +0.04% ao mes | 103 operacoes | WR: 53.4% | DD: 0.75%
10. HFTBrain_v59 = +0.01% ao mes |  90 operacoes | WR: 47.8%

STATUS: Target NOT met yet (+0.92% best vs +10% target)
IMPROVEMENT: Round 1 best was -1.87%, Round 2 best is +0.92% (first profitable!)
KEY FIX: MIN_HOLD stoploss protection prevented premature stops
PATTERN: Winners have 80-113 trades/month, ENTRY_SCORE=9, LEVERAGE=2-3
NEXT: Fast evaluator testing 300+ combos to find optimal params


============================================================
FAST EVALUATION - 2026-02-27 15:17
(100 combos tested in seconds)
============================================================

fast_v27     = +1.14% | 91 trades | WR: 51.6% | dur: 1:00
fast_v31     = +1.02% | 83 trades | WR: 50.6% | dur: 1:00
fast_v26     = +1.00% | 79 trades | WR: 49.4% | dur: 1:05
fast_v96     = +1.00% | 89 trades | WR: 51.7% | dur: 1:03
fast_v94     = +0.94% | 88 trades | WR: 51.1% | dur: 1:04
fast_v22     = +0.92% | 106 trades | WR: 50.0% | dur: 1:05
fast_v37     = +0.83% | 82 trades | WR: 47.6% | dur: 0:58
fast_v20     = +0.82% | 86 trades | WR: 51.2% | dur: 1:07
fast_v72     = +0.81% | 91 trades | WR: 50.5% | dur: 1:04
fast_v84     = +0.79% | 87 trades | WR: 49.4% | dur: 1:10
fast_v38     = +0.78% | 81 trades | WR: 46.9% | dur: 1:00
fast_v39     = +0.76% | 101 trades | WR: 48.5% | dur: 1:11
fast_v15     = +0.75% | 107 trades | WR: 53.3% | dur: 1:06
fast_v34     = +0.74% | 90 trades | WR: 47.8% | dur: 1:02
fast_v83     = +0.74% | 108 trades | WR: 50.0% | dur: 1:03
fast_v69     = +0.71% | 80 trades | WR: 46.2% | dur: 1:10
fast_v92     = +0.70% | 105 trades | WR: 48.6% | dur: 1:16
fast_v77     = +0.69% | 73 trades | WR: 45.2% | dur: 1:08
fast_v97     = +0.69% | 79 trades | WR: 49.4% | dur: 1:06
fast_v73     = +0.66% | 87 trades | WR: 49.4% | dur: 1:12

Best params:
{
  "ENTRY_SCORE_MIN": 9,
  "ML_CONFIDENCE": 1.1,
  "TP_TREND": 0.02,
  "TP_RANGE": 0.014,
  "TP_VOLATILE": 0.03,
  "SL_TREND": -0.026,
  "SL_RANGE": -0.017,
  "SL_VOLATILE": -0.026,
  "ADX_TREND": 26,
  "BB_WIDTH_RANGE": 0.025,
  "VOL_SPIKE": 2.4,
  "LEVERAGE": 3,
  "MAX_HOLD_CANDLES": 96,
  "MIN_HOLD_CANDLES": 10,
  "TRAIL_TRIGGER": 0.007,
  "TRAIL_OFFSET": 0.008
}
