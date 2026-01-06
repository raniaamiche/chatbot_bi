# chatbot_core.py

from typing import Optional, List, Set
import re
import ollama
from prompt import SYSTEM_PROMPT

# Nom du modèle LLM utilisé via Ollama
MODEL_NAME = "mistral"


def _extract_tokens_from_csv_context(context: str, max_tokens: int = 25) -> Set[str]:
    """
    Objectif :
    Extraire des mots clés représentatifs du contenu du CSV
    (ex : noms de régions, catégories, produits, périodes, etc.).

    Pourquoi :
    Ces mots servent de référence pour vérifier que le modèle
    ne mentionne pas de valeurs ou catégories inexistantes
    (réduction des hallucinations).

    Méthode :
    - Extraction de mots via expressions régulières
    - Suppression des mots génériques sans valeur analytique
    - Limitation du nombre de mots pour rester efficace
    """
    if not context:
        return set()

    # Extraction de mots (lettres, chiffres, accents)
    words = re.findall(r"[A-Za-zÀ-ÿ0-9_]+", context.lower())

    # Mots génériques à exclure
    blacklist = {
        "csv", "colonnes", "fichier", "lignes", "source", "unique",
        "dimension", "mesure", "valeurs", "comparaison", "tendance",
        "recommandations", "fin", "de", "la", "le", "les", "des",
        "et", "en", "du", "au", "par", "sur", "avec"
    }

    # Filtrage des mots significatifs
    filtered = [w for w in words if len(w) >= 3 and w not in blacklist]

    # Suppression des doublons + limite de taille
    unique_tokens = []
    seen = set()
    for word in filtered:
        if word not in seen:
            unique_tokens.append(word)
            seen.add(word)
        if len(unique_tokens) >= max_tokens:
            break

    return set(unique_tokens)


def _extract_numbers(text: str) -> List[float]:
    """
    Objectif :
    Extraire les valeurs numériques présentes dans un texte.

    Pourquoi :
    Permet de comparer les chiffres mentionnés par le modèle
    avec ceux réellement présents dans le CSV.

    Exemple :
    "Mars : 16000, Avril : 26000" → [16000.0, 26000.0]
    """
    if not text:
        return []

    numbers = re.findall(r"[-+]?\d+(?:[.,]\d+)?", text)
    extracted = []

    for num in numbers:
        num = num.replace(",", ".")
        try:
            extracted.append(float(num))
        except ValueError:
            pass

    return extracted


def _extract_numbers_from_context(context: str, max_n: int = 80) -> Set[float]:
    """
    Objectif :
    Récupérer les valeurs numériques réellement présentes
    dans le CSV fourni.

    Pourquoi :
    Ces valeurs servent de référence pour détecter
    toute invention de chiffres par le modèle.
    """
    return set(_extract_numbers(context)[:max_n])


def _looks_like_hallucination(answer: str, context: str) -> bool:
    """
    Objectif :
    Détecter si la réponse du modèle contient des hallucinations.

    Méthode :
    - Vérification de la présence de mots non issus du CSV
    - Vérification de chiffres non présents dans le CSV

    Remarque :
    Cette détection est heuristique (approximative) mais
    très efficace pour un chatbot académique.
    """
    if not context:
        return False

    allowed_tokens = _extract_tokens_from_csv_context(context)
    allowed_numbers = _extract_numbers_from_context(context)

    answer_tokens = set(re.findall(r"[A-Za-zÀ-ÿ0-9_]+", answer.lower()))
    answer_numbers = _extract_numbers(answer)

    # Vérification des tokens inconnus
    content_tokens = {t for t in answer_tokens if len(t) >= 3}
    unknown_tokens = [t for t in content_tokens if t not in allowed_tokens]

    too_many_unknown_tokens = len(unknown_tokens) > 35

    # Vérification des chiffres inventés
    suspicious_numbers = 0
    for num in answer_numbers:
        if num in (1.0, 2.0, 3.0, 4.0, 5.0):
            continue
        if all(abs(num - ref) > 0.0001 for ref in allowed_numbers):
            suspicious_numbers += 1

    too_many_unknown_numbers = suspicious_numbers >= 2

    return too_many_unknown_tokens or too_many_unknown_numbers


def ask_chatbot(user_message: str, context: Optional[str] = None) -> str:
    """
    Fonction principale appelée par Flask.

    Rôle :
    - Envoyer la question de l'utilisateur au modèle LLM
    - Encadrer la réponse par des règles strictes si un CSV est fourni
    - Corriger automatiquement la réponse en cas d'hallucination

    Cas d'utilisation :
    1) Sans CSV : réponse pédagogique générale sur Power BI
    2) Avec CSV : analyse descriptive fidèle aux données fournies
    """

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if context:
        messages.append({
            "role": "system",
            "content": (
                "Le CSV suivant est la SEULE source de vérité. "
                "Analyse uniquement les données présentes et respecte le format demandé."
            )
        })

        messages.append({"role": "user", "content": context})

    messages.append({"role": "user", "content": user_message})

    # Première génération de réponse
    response = ollama.chat(model=MODEL_NAME, messages=messages)
    answer = response["message"]["content"]

    # Vérification et correction en cas d'hallucination
    if context and _looks_like_hallucination(answer, context):
        messages.append({
            "role": "system",
            "content": (
                "Certaines informations ne figurent pas dans le CSV. "
                "Merci de corriger l'analyse en utilisant exclusivement "
                "les colonnes et valeurs présentes dans les données fournies."
            )
        })
        response = ollama.chat(model=MODEL_NAME, messages=messages)
        answer = response["message"]["content"]

    return answer
