# Guide de Lancement : Polymarket BTC 5m Tracker (V2)

Ce document récapitule les étapes pour configurer et lancer le bot de collecte de données Polymarket avec le nouveau dashboard interactif et le suivi Chainlink.

## 1. Répertoire de Travail
Toutes les commandes doivent être exécutées depuis la racine du projet :
```bash
cd "/home/clementbondaz-sanson/Documents/Projet code/Récuperation donnée polymarket"
```

## 2. Configuration de l'Environnement (.venv & .env)

### Installation Automatique (Recommandé)
Le script `install.py` s'occupe de créer l'environnement virtuel, d'installer les dépendances et de générer le fichier `.env` :
```bash
python3 install.py
```
*Note : Si `.venv` existe déjà, le script vous demandera s'il faut le recréer.*

### Configuration Manuelle du .env
Vérifiez que votre fichier `.env` à la racine contient au moins ces lignes :
```env
GAMMA_BASE_URL=https://gamma-api.polymarket.com
POLYMARKET_WS_URL=wss://ws-subscriptions-clob.polymarket.com/ws/market
BINANCE_WS_URL=wss://stream.binance.com:9443/ws/btcusdt@trade
SAMPLE_INTERVAL_MS=500
VOL_WINDOW_TICKS=120
DISCOVERY_INTERVAL_SECONDS=20
LOG_LEVEL=INFO
DATA_DIR=data_5m
LOG_DIR=logs
```

## 3. Commandes de Lancement

### Lancer le Bot (Dashboard Interactif)
Pour démarrer la collecte avec la visualisation en direct :
```bash
.venv/bin/python -m collector.cli run
```

### Arrêter le Bot
Appuyez sur **`CTRL + C`** dans le terminal. Le bot fermera proprement les connexions et enregistrera les dernières données dans le CSV en cours.

## 4. Visualisation et Données

### Le Dashboard Live
Une fois lancé, vous verrez :
- **Header** : La fenêtre active (ex: `btc-updown-5m-1774680000`) et le **Strike Price** (prix de départ Chainlink).
- **Stats** : Les prix spot en temps réel (Chainlink vs Binance) et les derniers prix "Taker" UP/DOWN.
- **Charts** : Graphiques ASCII montrant la tendance du BTC et des prix des tokens.

### Les Fichiers de Données (CSV)
Les données sont stockées dans le dossier `data_5m/`.
- **Nom du fichier** : `btc_<timestamp_epoch>.csv`
- **Format** : `timestamp_ms, readable_ts, window_epoch, window_slug, strike_price, up_last_price, down_last_price, btc_spot_chainlink, btc_inst_vol`.

## 5. Maintenance
- **Logs** : Consultez `logs/app.log` pour les événements système et `logs/ws.log` pour le détail des flux WebSockets.
- **Mise à jour** : Si vous modifiez le code, relancez simplement `.venv/bin/pip install -e .` pour prendre en compte les changements structurels.
