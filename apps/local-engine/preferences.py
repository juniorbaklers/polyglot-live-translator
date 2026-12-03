"""Préférences locales bornées : vocabulaire indicatif et corrections exactes."""
import re
from languages import LANGUAGES
from terminology import validate_terms
from ai_experts import EXPERTS

DOMAINS = {
    "general": "",
    "ia": "artificial intelligence, AI, generative AI, large language model, LLM, prompt, inference, token, RAG, intelligence artificielle, modèle de langage",
    "machine_learning": "machine learning, supervised learning, unsupervised learning, regression, classification, features, training data, overfitting, cross-validation, apprentissage automatique, surapprentissage",
    "deep_learning": "deep learning, neural network, transformer, attention, embeddings, backpropagation, gradient descent, convolution, loss function, PyTorch, TensorFlow, apprentissage profond, réseau neuronal",
    "developpement": "software development, source code, function, class, variable, dependency, debugging, compiler, repository, Git, unit test, framework, développement logiciel, débogage, compilateur",

    "informatique": "Python, JavaScript, GitHub, DevOps, API, SQL, Docker, Kubernetes",
    "geographie": "GIS, SIG, FME, ETL, QGIS, raster, vecteur, projection, Sentinel, Landsat, géoréférencement",
    "commerce": "invoice, tax, VAT, revenue, balance sheet, cash flow, profit, facture, TVA, bilan, trésorerie, marge",
    "sondages": "survey, data, raw data, information, organized, unorganized, election, political party, vote, win, lose, BJP, Congress",
    "sante": "patient, diagnosis, treatment, symptoms, blood pressure, prescription, hospital, médecin, diagnostic, traitement, symptômes, santé",
    "droit": "law, court, judge, contract, evidence, liability, appeal, legislation, tribunal, juge, contrat, preuve, responsabilité, recours",
    "education": "lesson, teacher, student, learning, assessment, curriculum, classroom, pédagogie, enseignement, élève, apprentissage, évaluation",
    "sciences": "experiment, hypothesis, molecule, cell, energy, force, chemistry, biology, physics, expérience, hypothèse, cellule, énergie, physique",
    "mathematiques": "equation, variable, probability, statistics, mean, median, variance, sample, correlation, chi-square, équation, probabilité, médiane, échantillon",
    "finance": "investment, interest rate, inflation, stock, bond, portfolio, dividend, exchange rate, investissement, taux, action, obligation, dividende",
    "tourisme": "reservation, itinerary, hotel, flight, airport, transfer, visa, check-in, destination, réservation, itinéraire, vol, aéroport, séjour",
    "musique": "melody, rhythm, harmony, chord, chorus, verse, pitch, tempo, rehearsal, mélodie, rythme, accord, refrain, couplet, répétition",
    "religion": "faith, prayer, worship, scripture, gospel, sermon, church, congregation, foi, prière, louange, évangile, prédication, église",
    "sport": "team, match, score, goal, coach, training, referee, championship, équipe, but, entraîneur, entraînement, arbitre, championnat",
    "ingenierie": "engineering, voltage, current, circuit, torque, pressure, material, structure, construction, tension, courant, couple, matériau, bâtiment",
    "agriculture": "crop, soil, irrigation, harvest, seed, fertilizer, livestock, rainfall, culture, sol, récolte, semence, engrais, élevage",
    "actualites": "journalist, report, interview, headline, broadcast, source, editor, presse, reportage, entretien, titre, diffusion, rédaction",
}


def validate_preferences(options):
    """Valide et borne toutes les options reçues avant de les confier aux moteurs locaux."""
    if not isinstance(options, dict):
        raise ValueError("Réglages invalides")
    domain = options.get("domain", "general")
    glossary = options.get("glossary", "")
    corrections = options.get("corrections", [])
    quality = options.get("recognitionQuality", "balanced")
    if quality not in ("balanced", "precise"):
        raise ValueError("Qualité de reconnaissance invalide")
    if domain not in DOMAINS or not isinstance(glossary, str) or len(glossary) > 1500:
        raise ValueError("Domaine invalide ou glossaire trop long (1500 caractères)")
    if not isinstance(corrections, list) or len(corrections) > 100:
        raise ValueError("Au maximum 100 corrections locales")
    clean = []
    for item in corrections:
        if not isinstance(item, dict):
            raise ValueError("Correction invalide")
        values = [item.get(key) for key in ("original", "translation", "source", "target")]
        original, translation, source, target = values
        if not all(isinstance(value, str) for value in values) or not 0 < len(original) <= 2000 or not 0 < len(translation) <= 2000:
            raise ValueError("Correction vide ou trop longue")
        if source not in LANGUAGES or target not in LANGUAGES:
            raise ValueError("Langue de correction invalide")
        clean.append(dict(zip(("original", "translation", "source", "target"), values)))
    terms = validate_terms(options.get("terminology", {"version": 1, "entries": []}))
    backend = options.get("translationEngine", "classic")
    expert = options.get("expert", "general")
    model = options.get("aiModel", "")
    prompt = options.get("expertPrompt", "")
    voice = options.get("voiceEngine", "system")
    rate = options.get("voiceRate", 1)
    if backend not in ("classic", "ollama") or expert not in EXPERTS:
        raise ValueError("Moteur de traduction ou expert invalide")
    if not isinstance(model, str) or len(model) > 150 or (model and not re.fullmatch(r"[a-zA-Z0-9_.:/-]+", model)) or model.endswith((":cloud", "-cloud")):
        raise ValueError("Choisissez un modèle Ollama local")
    if not isinstance(prompt, str) or len(prompt) > 3000:
        raise ValueError("Prompt limité à 3000 caractères")
    if voice not in ("system", "auto", "piper") or isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0.8 <= rate <= 1.4:
        raise ValueError("Réglage vocal invalide")
    return {"terminology": terms, "translationEngine": backend, "expert": expert, "aiModel": model,
            "expertPrompt": prompt.strip(), "voiceEngine": voice, "voiceRate": rate, "domain": domain, "glossary": glossary.strip(), "corrections": clean, "recognitionQuality": quality}


def normalized(text):
    """Normalise casse et espaces pour comparer une phrase avec les corrections personnelles."""
    return re.sub(r"\s+", " ", text.strip()).casefold()
