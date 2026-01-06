# Chatbot Guide Power BI

## Objectif
Chatbot intelligent spécialisé dans Power BI :
- guide pédagogique (Power Query, DAX, visuels…)
- interprétation descriptive des visualisations (sans aide à la décision)

## Lancer
1) Installer Ollama et récupérer un modèle:
- ollama pull mistral

2) Installer dépendances Python:
- pip install -r requirements.txt

3) Démarrer:
- python app.py
- ouvrir http://127.0.0.1:5000

## CSV Power BI (option)
Exporter les données d’un visuel Power BI en CSV et remplacer:
data/exemple.csv
