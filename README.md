# Polymarket BTC Up/Down 5m Collector

Collecteur Python robuste pour suivre le marché **Bitcoin Up/Down 5m** de Polymarket et enregistrer des snapshots toutes les 500 ms.

## Features

- Découverte dynamique du marché actif via Gamma (`btc-updown-5m-<epoch>`).
- Ingestion WebSocket CLOB Polymarket (UP/DOWN best bid/ask).
- Ingestion WebSocket Binance spot BTC (`btcusdt@trade`).
- Volatilité instantanée (écart-type des rendements log sur fenêtre glissante).
- CSV par fenêtre 5 minutes: `data_5m/btc_<window_epoch>.csv`.
- Logging exhaustif Loguru avec rotation.
- Wizard CLI d'installation et de validation connectivité.

## Installation rapide

```bash
python install.py
```

Puis lancer:

```bash
python -m collector.cli run
```

## Format CSV

Colonnes:

`timestamp_ms,iso_ts,window_epoch,window_slug,up_best_bid,up_best_ask,down_best_bid,down_best_ask,btc_spot,btc_inst_vol`

## Notes

- Aucune clé API n'est nécessaire pour ce scope (endpoints publics).
- Le service est conçu pour tourner en continu avec reconnexions automatiques.
