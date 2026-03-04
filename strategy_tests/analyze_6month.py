"""Analyze 6-month backtest results vs fast eval predictions."""
import re, os

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

strategies = [
    ('v4_20', '+25.65%'), ('v4_43', '+23.06%'), ('v4_21', '+22.19%'),
    ('v3_30', '+19.01%'), ('v4_39', '+18.41%'), ('v3_48', '+17.54%'),
    ('v4_35', '+16.95%'), ('v4_16', '+16.77%'), ('v4_23', '+16.54%'),
    ('v4_34', '+16.36%'), ('v4_41', '+16.19%'), ('v4_44', '+15.76%'),
    ('v4_36', '+15.49%'), ('v4_15', '+15.07%'),
]

header = "{:<20} {:>8} {:>8} {:>8} {:>7} {:>6} | {:>8} {:>8} {:>8}".format(
    'Strategy', 'Fast', 'Real6M', 'Monthly', 'Trades', 'WR%',
    'TP+ROI', 'Trail', 'Trail%'
)
print(header)
print("-" * 100)

for strat, fast in strategies:
    logfile = os.path.join(RESULTS_DIR, "backtest_HFTBrain_{}.log".format(strat))
    try:
        with open(logfile, encoding='utf-8') as f:
            text = f.read()
    except:
        print("HFTBrain_{:<14} {:>8} ERROR".format(strat, fast))
        continue

    # Parse TOTAL line
    total_m = re.search(
        r'\|\s*TOTAL\s*\|\s*(\d+)\s*\|\s*([-\d.]+)\s*\|\s*([-\d.]+)\s*\|\s*([-\d.]+)\s*\|',
        text
    )
    if not total_m:
        print("HFTBrain_{:<14} {:>8} NO PARSE".format(strat, fast))
        continue

    trades = int(total_m.group(1))
    tot_usdt = float(total_m.group(3))
    tot_pct = float(total_m.group(4))
    monthly = tot_pct / 6.0

    # Win rate
    wr_m = re.search(r'(\d+)\s+0\s+(\d+)\s+([\d.]+)\s*\|', text)
    wr = float(wr_m.group(3)) if wr_m else 0

    # Count exits by type
    tp_ext_m = re.search(r'tp_extended\s*\|\s*(\d+)', text)
    roi_m = re.search(r'\|\s*roi\s*\|\s*(\d+)', text)
    trail_m = re.search(r'trailing_stop_loss\s*\|\s*(\d+)', text)

    tp_ext = int(tp_ext_m.group(1)) if tp_ext_m else 0
    roi = int(roi_m.group(1)) if roi_m else 0
    trail = int(trail_m.group(1)) if trail_m else 0
    tp_total = tp_ext + roi
    trail_pct = 100.0 * trail / max(trades, 1)

    print("HFTBrain_{:<14} {:>8} {:>+7.1f}% {:>+7.1f}% {:>7} {:>5.1f}% | {:>8} {:>8} {:>7.0f}%".format(
        strat, fast, tot_pct, monthly, trades, wr, tp_total, trail, trail_pct
    ))

print()
print("=" * 100)
print("DIAGNOSTICO COMPLETO:")
print("=" * 100)
print()
print("PROBLEMA CENTRAL: trailing_stop_loss responde por 89-95% dos trades e perde dinheiro")
print()
print("Como funciona agora:")
print("  1. Trade abre com alta alavancagem (10-18x)")
print("  2. Se sobe 0.7%, trailing stop ativa com 0.1% de offset")
print("  3. Na maioria dos casos, preco reverte e trailing stop fecha trade")
print("  4. Apenas ~9% dos trades chegam ao TP extended (esses sao MUITO lucrativos)")
print("  5. O trailing stop fecha cedo demais, antes do trade ter chance de lucrar")
print()
print("No fast evaluator:")
print("  - Usava dados de 1 mes com predicoes ML fixas (cacheadas)")
print("  - Os parametros foram otimizados para AQUELE mes especifico")
print("  - O trailing stop foi simulado de forma mais simples")
print("  - Resultado: overfit massivo ao periodo de teste")
print()
print("No backtest real de 6 meses:")
print("  - ML retreina a cada 14 dias com dados diferentes")
print("  - Predicoes mudam a cada periodo de treino")
print("  - Parametros otimizados para Nov/2025 nao funcionam em outros meses")
print("  - trailing_stop_loss do freqtrade e mais rigoroso que a simulacao")
print()
print("SOLUCOES PROPOSTAS:")
print("  1. REMOVER trailing stop - usar apenas TP, SL, e timeout")
print("  2. REDUZIR leverage para 3-5x (menos amplificacao de ruido)")
print("  3. ALARGAR stoploss (-3% a -5% ao inves de -0.7% a -1.6%)")
print("  4. Usar WALK-FORWARD no fast eval (multi-mes, nao 1 mes)")
print("  5. Otimizar com 6 meses de dados (nao 1 mes cacheado)")
