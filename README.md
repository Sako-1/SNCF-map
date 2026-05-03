# SNCF Map

Assistant de transport ferroviaire avec carte interactive. Pose des questions en français et obtiens des réponses en temps réel depuis l'API SNCF.

## Téléchargement

👉 **[Télécharger SNCF_map.exe](../../releases/latest)** — Windows, aucune installation requise.

Au premier lancement, un assistant de configuration vous guidera pour :
- Renseigner votre clé API SNCF (gratuite sur [numerique.sncf.com](https://numerique.sncf.com/startup/api))
- Précharger les tuiles de carte pour une utilisation hors-ligne

## Fonctionnalités

- **Carte interactive** — zoom rapide à la molette, centré sur le curseur
- **Questions en langage naturel** — "y a-t-il une gare à Colomiers ?", "trains de Paris à Lyon", "mon train est en retard ?"
- **Temps réel SNCF** — départs, perturbations, itinéraires via l'API Navitia
- **Tuiles hors-ligne** — carte disponible sans connexion après préchargement
- **IA locale** — modèle Qwen2.5-1.5B tournant entièrement sur votre machine

## Construire depuis les sources

Nécessite Python 3.10+ et une connexion internet.

```bat
git clone https://github.com/votre-user/SNCF-map
cd SNCF-map
build.bat
```

Le fichier `dist\SNCF_map\SNCF_map.exe` est généré automatiquement.

## Clé API SNCF

Inscription gratuite sur [numerique.sncf.com/startup/api](https://numerique.sncf.com/startup/api).  
La clé est demandée au premier lancement et sauvegardée localement dans `config.json`.

## Stack

Python · CustomTkinter · tkintermapview · Transformers (Qwen2.5-1.5B) · FastAPI · SNCF Navitia API
