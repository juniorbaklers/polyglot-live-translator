# GUIDE -- TABLE UNIQUE DES LANGUES DE GUELAGLOU (202 langues de NLLB-200), ajoutee le 18/12/2026.
#  Chaque ligne de LANGUES : (code GUELAGLOU, code NLLB, nom affiche en francais, code Whisper ou None).
#   - code GUELAGLOU : code ISO 639-1 (2 lettres) s'il existe, sinon ISO 639-3 (3 lettres). Les variantes
#     d'ecriture ont un suffixe en minuscules (ex. « zh-hant », « ace-arab ») : c'est le format accepte
#     par terminology.LANGUAGE_CODE et par le serveur.
#   - code NLLB : jeton de langue du modele (liste FLORES-200). Les 202 jetons ont ete releves dans
#     models/african/nllb/tokenizer.json le 18/12/2026 ; verifier_codes_nllb() refait ce controle.
#   - nom affiche : NE PAS changer le nom des 36 langues d'origine (ex. « Dioula (expérimental) ») :
#     glou_video_prefs.json et « Mes travaux » retrouvent la langue choisie par son nom.
#   - code Whisper : la langue peut etre ECOUTEE par Whisper (liste de faster_whisper/tokenizer.py),
#     seulement quand le code Whisper est le meme que le code GUELAGLOU (sinon None : le code est
#     passe tel quel a Whisper). Le cantonais (yue) n'existe que dans Whisper large-v3 : laisse a None.
#  Pour AJOUTER une langue : une ligne ici suffit (traduction). Reconnaissance par Meta MMS :
#  reconnaissance_mms.CODES ; voix : voix_genre.KOKORO, models/voices (Piper) ou models/voices_mms (MMS).
#  Fonctions utiles :
#   - capacites(code) : ce qui marche SUR CE PC pour une langue (traduction, ecoute, doublage).
#   - resume_capacites(code) : la meme chose en une courte phrase (affichee dans les listes).
#   - verifier_codes_nllb() : codes NLLB absents du modele installe (liste vide = tout va bien).
# Licence du modele NLLB-200 : CC-BY-NC-4.0 (accepte par l'utilisateur, GUELAGLOU n'etant pas vendu).
"""Table des 202 langues de NLLB-200 et capacites de chaque langue sur ce PC."""
import json
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
NLLB_DIR = ENGINE / "models" / "african" / "nllb"

# (code GUELAGLOU, code NLLB, nom en francais, code Whisper ou None)
LANGUES = [
    # --- les 36 langues d'origine (noms inchanges) ---
    ("fr", "fra_Latn", "Français", "fr"),
    ("en", "eng_Latn", "Anglais", "en"),
    ("es", "spa_Latn", "Espagnol", "es"),
    ("zh", "zho_Hans", "Chinois simplifié", "zh"),
    ("dyu", "dyu_Latn", "Dioula (expérimental)", None),
    ("bci", "bci_Latn", "Baoulé (expérimental)", None),       # modele specialise (pas dans NLLB-200 de base)
    ("wol", "wol_Latn", "Wolof (expérimental)", None),
    ("de", "deu_Latn", "Allemand", "de"),
    ("it", "ita_Latn", "Italien", "it"),
    ("pt", "por_Latn", "Portugais", "pt"),
    ("ar", "arb_Arab", "Arabe", "ar"),
    ("ru", "rus_Cyrl", "Russe", "ru"),
    ("nl", "nld_Latn", "Néerlandais", "nl"),
    ("tr", "tur_Latn", "Turc", "tr"),
    ("ja", "jpn_Jpan", "Japonais", "ja"),
    ("ko", "kor_Hang", "Coréen", "ko"),
    ("hi", "hin_Deva", "Hindi", "hi"),
    ("fa", "pes_Arab", "Persan", "fa"),
    ("pl", "pol_Latn", "Polonais", "pl"),
    ("uk", "ukr_Cyrl", "Ukrainien", "uk"),
    ("vi", "vie_Latn", "Vietnamien", "vi"),
    ("id", "ind_Latn", "Indonésien", "id"),
    ("sw", "swh_Latn", "Swahili", "sw"),
    ("ha", "hau_Latn", "Haoussa", "ha"),
    ("yo", "yor_Latn", "Yoruba", "yo"),
    ("ig", "ibo_Latn", "Igbo", None),
    ("bm", "bam_Latn", "Bambara", None),
    ("ak", "aka_Latn", "Akan / Twi", None),
    ("ee", "ewe_Latn", "Éwé", None),
    ("mos", "mos_Latn", "Mooré", None),
    ("ff", "fuv_Latn", "Peul (Fulfulde)", None),
    ("ln", "lin_Latn", "Lingala", "ln"),
    ("am", "amh_Ethi", "Amharique", "am"),
    ("so", "som_Latn", "Somali", "so"),
    ("zu", "zul_Latn", "Zoulou", None),
    ("rw", "kin_Latn", "Kinyarwanda", None),
    # --- les autres langues de NLLB-200 (ajoutees le 18/12/2026), par ordre alphabetique du code NLLB ---
    ("ace-arab", "ace_Arab", "Acehnais (écriture arabe)", None),
    ("ace", "ace_Latn", "Acehnais", None),
    ("acm", "acm_Arab", "Arabe mésopotamien (Irak)", None),
    ("acq", "acq_Arab", "Arabe taizzi-adeni (Yémen)", None),
    ("aeb", "aeb_Arab", "Arabe tunisien", None),
    ("af", "afr_Latn", "Afrikaans", "af"),
    ("ajp", "ajp_Arab", "Arabe levantin du Sud", None),
    ("sq", "als_Latn", "Albanais", "sq"),
    ("apc", "apc_Arab", "Arabe levantin du Nord", None),
    ("ars", "ars_Arab", "Arabe najdi (Arabie saoudite)", None),
    ("ary", "ary_Arab", "Arabe marocain (darija)", None),
    ("arz", "arz_Arab", "Arabe égyptien", None),
    ("as", "asm_Beng", "Assamais", "as"),
    ("ast", "ast_Latn", "Asturien", None),
    ("awa", "awa_Deva", "Awadhi", None),
    ("ay", "ayr_Latn", "Aymara", None),
    ("azb", "azb_Arab", "Azéri du Sud (écriture arabe)", None),
    ("az", "azj_Latn", "Azéri", "az"),
    ("ba", "bak_Cyrl", "Bachkir", "ba"),
    ("ban", "ban_Latn", "Balinais", None),
    ("be", "bel_Cyrl", "Biélorusse", "be"),
    ("bem", "bem_Latn", "Bemba", None),
    ("bn", "ben_Beng", "Bengali", "bn"),
    ("bho", "bho_Deva", "Bhojpuri", None),
    ("bjn-arab", "bjn_Arab", "Banjar (écriture arabe)", None),
    ("bjn", "bjn_Latn", "Banjar", None),
    ("bo", "bod_Tibt", "Tibétain", "bo"),
    ("bs", "bos_Latn", "Bosnien", "bs"),
    ("bug", "bug_Latn", "Bugis", None),
    ("bg", "bul_Cyrl", "Bulgare", "bg"),
    ("ca", "cat_Latn", "Catalan", "ca"),
    ("ceb", "ceb_Latn", "Cebuano", None),
    ("cs", "ces_Latn", "Tchèque", "cs"),
    ("cjk", "cjk_Latn", "Tchokwé", None),
    ("ckb", "ckb_Arab", "Kurde central (sorani)", None),
    ("crh", "crh_Latn", "Tatar de Crimée", None),
    ("cy", "cym_Latn", "Gallois", "cy"),
    ("da", "dan_Latn", "Danois", "da"),
    ("dik", "dik_Latn", "Dinka", None),
    ("dz", "dzo_Tibt", "Dzongkha (Bhoutan)", None),
    ("el", "ell_Grek", "Grec", "el"),
    ("eo", "epo_Latn", "Espéranto", None),
    ("et", "est_Latn", "Estonien", "et"),
    ("eu", "eus_Latn", "Basque", "eu"),
    ("fo", "fao_Latn", "Féroïen", "fo"),
    ("fj", "fij_Latn", "Fidjien", None),
    ("fi", "fin_Latn", "Finnois", "fi"),
    ("fon", "fon_Latn", "Fon", None),
    ("fur", "fur_Latn", "Frioulan", None),
    ("om", "gaz_Latn", "Oromo", None),
    ("gd", "gla_Latn", "Gaélique écossais", None),
    ("ga", "gle_Latn", "Irlandais", None),
    ("gl", "glg_Latn", "Galicien", "gl"),
    ("gn", "grn_Latn", "Guarani", None),
    ("gu", "guj_Gujr", "Gujarati", "gu"),
    ("ht", "hat_Latn", "Créole haïtien", "ht"),
    ("he", "heb_Hebr", "Hébreu", "he"),
    ("hne", "hne_Deva", "Chhattisgarhi", None),
    ("hr", "hrv_Latn", "Croate", "hr"),
    ("hu", "hun_Latn", "Hongrois", "hu"),
    ("hy", "hye_Armn", "Arménien", "hy"),
    ("ilo", "ilo_Latn", "Ilocano", None),
    ("is", "isl_Latn", "Islandais", "is"),
    ("jv", "jav_Latn", "Javanais", None),                 # Whisper dit « jw » : code different, laisse a None
    ("kab", "kab_Latn", "Kabyle", None),
    ("kac", "kac_Latn", "Jingpho (kachin)", None),
    ("kam", "kam_Latn", "Kamba", None),
    ("kn", "kan_Knda", "Kannada", "kn"),
    ("ks", "kas_Arab", "Cachemiri (écriture arabe)", None),
    ("ks-deva", "kas_Deva", "Cachemiri (devanagari)", None),
    ("ka", "kat_Geor", "Géorgien", "ka"),
    ("kk", "kaz_Cyrl", "Kazakh", "kk"),
    ("kbp", "kbp_Latn", "Kabiyè", None),
    ("kea", "kea_Latn", "Créole cap-verdien", None),
    ("mn", "khk_Cyrl", "Mongol", "mn"),
    ("km", "khm_Khmr", "Khmer (cambodgien)", "km"),
    ("ki", "kik_Latn", "Kikuyu", None),
    ("ky", "kir_Cyrl", "Kirghiz", None),
    ("kmb", "kmb_Latn", "Kimbundu", None),
    ("kmr", "kmr_Latn", "Kurde du Nord (kurmandji)", None),
    ("knc-arab", "knc_Arab", "Kanouri (écriture arabe)", None),
    ("knc", "knc_Latn", "Kanouri", None),
    ("kg", "kon_Latn", "Kikongo", None),
    ("lo", "lao_Laoo", "Lao", "lo"),
    ("lij", "lij_Latn", "Ligure", None),
    ("li", "lim_Latn", "Limbourgeois", None),
    ("lt", "lit_Latn", "Lituanien", "lt"),
    ("lmo", "lmo_Latn", "Lombard", None),
    ("ltg", "ltg_Latn", "Latgalien", None),
    ("lb", "ltz_Latn", "Luxembourgeois", "lb"),
    ("lua", "lua_Latn", "Tshiluba (luba-kasaï)", None),
    ("lg", "lug_Latn", "Luganda", None),
    ("luo", "luo_Latn", "Luo (dholuo)", None),
    ("lus", "lus_Latn", "Mizo", None),
    ("lv", "lvs_Latn", "Letton", "lv"),
    ("mag", "mag_Deva", "Magahi", None),
    ("mai", "mai_Deva", "Maïthili", None),
    ("ml", "mal_Mlym", "Malayalam", "ml"),
    ("mr", "mar_Deva", "Marathi", "mr"),
    ("min", "min_Latn", "Minangkabau", None),
    ("mk", "mkd_Cyrl", "Macédonien", "mk"),
    ("mt", "mlt_Latn", "Maltais", "mt"),
    ("mni", "mni_Beng", "Manipuri (meitei)", None),
    ("mi", "mri_Latn", "Maori", "mi"),
    ("my", "mya_Mymr", "Birman", "my"),
    ("nn", "nno_Latn", "Norvégien nynorsk", "nn"),
    ("no", "nob_Latn", "Norvégien (bokmål)", "no"),
    ("ne", "npi_Deva", "Népalais", "ne"),
    ("nso", "nso_Latn", "Sotho du Nord (sepedi)", None),
    ("nus", "nus_Latn", "Nuer", None),
    ("ny", "nya_Latn", "Chichewa (nyanja)", None),
    ("oc", "oci_Latn", "Occitan", "oc"),
    ("or", "ory_Orya", "Odia (oriya)", None),
    ("pag", "pag_Latn", "Pangasinan", None),
    ("pa", "pan_Guru", "Pendjabi", "pa"),
    ("pap", "pap_Latn", "Papiamento", None),
    ("ps", "pbt_Arab", "Pachto", "ps"),
    ("mg", "plt_Latn", "Malgache", "mg"),
    ("prs", "prs_Arab", "Dari (Afghanistan)", None),
    ("qu", "quy_Latn", "Quechua", None),
    ("ro", "ron_Latn", "Roumain", "ro"),
    ("rn", "run_Latn", "Kirundi", None),
    ("sg", "sag_Latn", "Sango", None),
    ("sa", "san_Deva", "Sanskrit", "sa"),
    ("sat", "sat_Beng", "Santali", None),
    ("scn", "scn_Latn", "Sicilien", None),
    ("shn", "shn_Mymr", "Shan", None),
    ("si", "sin_Sinh", "Cingalais", "si"),
    ("sk", "slk_Latn", "Slovaque", "sk"),
    ("sl", "slv_Latn", "Slovène", "sl"),
    ("sm", "smo_Latn", "Samoan", None),
    ("sn", "sna_Latn", "Shona", "sn"),
    ("sd", "snd_Arab", "Sindhi", "sd"),
    ("st", "sot_Latn", "Sotho du Sud", None),
    ("sc", "srd_Latn", "Sarde", None),
    ("sr", "srp_Cyrl", "Serbe", "sr"),
    ("ss", "ssw_Latn", "Swati", None),
    ("su", "sun_Latn", "Soundanais", "su"),
    ("sv", "swe_Latn", "Suédois", "sv"),
    ("szl", "szl_Latn", "Silésien", None),
    ("ta", "tam_Taml", "Tamoul", "ta"),
    ("taq", "taq_Latn", "Tamasheq (touareg)", None),
    ("taq-tfng", "taq_Tfng", "Tamasheq (tifinagh)", None),
    ("tt", "tat_Cyrl", "Tatar", "tt"),
    ("te", "tel_Telu", "Télougou", "te"),
    ("tg", "tgk_Cyrl", "Tadjik", "tg"),
    ("tl", "tgl_Latn", "Tagalog (filipino)", "tl"),
    ("th", "tha_Thai", "Thaï", "th"),
    ("ti", "tir_Ethi", "Tigrigna", None),
    ("tpi", "tpi_Latn", "Tok pisin", None),
    ("tn", "tsn_Latn", "Tswana", None),
    ("ts", "tso_Latn", "Tsonga", None),
    ("tk", "tuk_Latn", "Turkmène", "tk"),
    ("tum", "tum_Latn", "Tumbuka", None),
    ("tw", "twi_Latn", "Twi", None),
    ("tzm", "tzm_Tfng", "Tamazight du Maroc central (tifinagh)", None),
    ("ug", "uig_Arab", "Ouïghour", None),
    ("umb", "umb_Latn", "Umbundu", None),
    ("ur", "urd_Arab", "Ourdou", "ur"),
    ("uz", "uzn_Latn", "Ouzbek", "uz"),
    ("vec", "vec_Latn", "Vénitien", None),
    ("war", "war_Latn", "Waray", None),
    ("xh", "xho_Latn", "Xhosa", None),
    ("yi", "ydd_Hebr", "Yiddish", "yi"),
    ("yue", "yue_Hant", "Cantonais", None),
    ("zh-hant", "zho_Hant", "Chinois traditionnel", None),
    ("ms", "zsm_Latn", "Malais", "ms"),
]

# Dictionnaires derives de la table (a ne pas modifier a la main).
TOKENS = {code: token for code, token, _nom, _w in LANGUES}            # code GUELAGLOU -> jeton NLLB
NOMS = {code: nom for code, _t, nom, _w in LANGUES}                    # code -> nom affiche
WHISPER = {code for code, _t, _n, w in LANGUES if w}                   # langues que Whisper peut ecouter
# Langues ecrites sans espace entre les mots : les morceaux traduits sont colles sans espace et les
# sous-titres sont coupes par caractere (export_video.NO_SPACE_LANGUAGES).
SANS_ESPACE = {"zh", "zh-hant", "yue", "ja", "th", "lo", "km", "my", "bo", "dz", "shn"}
# Qualite incertaine (VERIFIER_LANGUES.cmd du 18/12/2026, phrase « Bonjour, comment allez-vous ? ») :
# phrase laissee en anglais (cebuano, waray, kanouri), salutation laissee en francais ou en anglais,
# ou repetitions (tsonga, tamazight). Bosnien et croate (« -Hello, kako si? ») ne sont pas mis ici :
# seule la salutation est restee, et ce sont des langues bien traduites dans des phrases normales.
# Pour retirer une langue de cette liste apres de meilleurs essais (ou avec MADLAD-400) : l'enlever ici.
QUALITE_INCERTAINE = {"ceb", "war", "knc", "ts", "tzm", "wol", "bm", "ff", "ln", "ban", "lua", "oc", "fur",
                      "gd", "kmr", "lij"}
# Le baoule a son propre modele (GaindeNdiaye/nllb-baoule-v1) : il n'est pas dans NLLB-200 de base.
HORS_NLLB = {"bci"}


def verifier_codes_nllb(dossier=NLLB_DIR):
    """Codes GUELAGLOU dont le jeton NLLB est ABSENT du modele installe (liste vide = tout est accepte).
    Lit tokenizer.json (sans charger le modele). Renvoie None si le modele n'est pas installe."""
    fichier = Path(dossier) / "tokenizer.json"
    if not fichier.is_file():
        return None
    data = json.loads(fichier.read_text(encoding="utf-8"))
    vocab = data.get("model", {}).get("vocab", {})
    connus = set(vocab if isinstance(vocab, dict) else (item[0] for item in vocab))
    connus |= {item.get("content") for item in data.get("added_tokens", [])}
    return [code for code, token in TOKENS.items() if code not in HORS_NLLB and token not in connus]


def _mms_ecoute():
    """Langues que Meta MMS sait ecouter sur ce PC (adaptateurs installes), et celles qu'il saurait ecouter."""
    try:
        import reconnaissance_mms
        return reconnaissance_mms.supported() if reconnaissance_mms.installed() else set(), set(reconnaissance_mms.CODES)
    except Exception:
        return set(), set()


_CACHE = {}


def capacites(code, rafraichir=False):
    """Ce qui marche pour une langue SUR CE PC :
    {"traduction": "NLLB-200" | "Modèle baoulé" | None,
     "ecoute": "Whisper" | "Meta MMS" | None,             (reconnaissance de la voix, langue source)
     "doublage": "Kokoro" | "Piper" | "Meta MMS" | None,  (voix traduite, langue cible)
     "a_installer": [textes]}                             (ce qu'un installateur de GUELAGLOU peut ajouter)
    Le resultat est garde en memoire ; rafraichir=True apres une installation."""
    if code in _CACHE and not rafraichir:
        return _CACHE[code]
    a_installer = []
    # Traduction : NLLB-200 installe (models/african/nllb), le baoule a son modele a part.
    if code == "bci":
        traduction = "Modèle baoulé" if (ENGINE / "models" / "african" / "baoule" / "model.bin").is_file() else None
        if traduction is None:
            a_installer.append("modèle baoulé (INSTALLER_LANGUES_AFRICAINES.cmd)")
    else:
        traduction = "NLLB-200" if (NLLB_DIR / "model.bin").is_file() else None
        if traduction is None:
            a_installer.append("NLLB-200 (INSTALLER_NLLB.cmd)")
    # Ecoute : Whisper (installe avec le moteur) ou Meta MMS (INSTALLER_MMS.cmd).
    if "__mms__" not in _CACHE or rafraichir:       # lu une seule fois pour les 203 langues
        _CACHE["__mms__"] = _mms_ecoute()
    mms_installe, mms_possible = _CACHE["__mms__"]
    if code in WHISPER:
        ecoute = "Whisper"
    elif code in mms_installe:
        ecoute = "Meta MMS"
    else:
        ecoute = None
        if code in mms_possible:
            a_installer.append("écoute Meta MMS (INSTALLER_MMS.cmd)")
    # Doublage : Kokoro, sinon Piper, sinon MMS-TTS (meme ordre que video-locale/doublage.py).
    doublage = None
    try:
        import voix_genre
        if code in voix_genre.KOKORO and (ENGINE / "models" / "kokoro" / "kokoro-v1.0.onnx").is_file():
            doublage = "Kokoro"
    except Exception:
        pass
    if doublage is None and (ENGINE / "models" / "voices" / f"{code}.onnx").is_file():
        doublage = "Piper"
    if doublage is None and (ENGINE / "models" / "voices_mms" / code / "config.json").is_file():
        doublage = "Meta MMS"
    _CACHE[code] = {"traduction": traduction, "ecoute": ecoute, "doublage": doublage, "a_installer": a_installer}
    return _CACHE[code]


def resume_capacites(code):
    """Courte phrase pour les listes : « texte · écoute Whisper · voix Piper ». Sans voix ni ecoute :
    « texte seulement ». Rien d'installe : « à installer ». Ajoute « qualité incertaine » pour QUALITE_INCERTAINE."""
    c = capacites(code)
    morceaux = []
    if c["traduction"]:
        morceaux.append("texte")
    if c["ecoute"]:
        morceaux.append("écoute " + c["ecoute"])
    if c["doublage"]:
        morceaux.append("voix " + c["doublage"])
    if not morceaux:
        return "à installer"
    texte = "texte seulement" if morceaux == ["texte"] else " · ".join(morceaux)
    if code in QUALITE_INCERTAINE and c["traduction"]:
        texte += " · qualité incertaine"          # resultat faible au test VERIFIER_LANGUES.cmd
    return texte


def tableau_capacites():
    """Toutes les langues : [(code, nom, jeton NLLB, traduction, ecoute, doublage)] (pour la documentation)."""
    lignes = []
    for code, token, nom, _w in LANGUES:
        c = capacites(code)
        lignes.append((code, nom, token, c["traduction"] or "-", c["ecoute"] or "-", c["doublage"] or "-"))
    return lignes


if __name__ == "__main__":
    # Diagnostic : python langues_nllb.py  -> nombre de langues, codes refuses par NLLB, capacites.
    absents = verifier_codes_nllb()
    print(f"{len(LANGUES)} langues dans GUELAGLOU.")
    print("Modèle NLLB-200 non installé." if absents is None else
          ("Tous les codes sont acceptés par NLLB-200." if not absents else f"Codes refusés par NLLB : {absents}"))
    for ligne in tableau_capacites():
        print(" | ".join(ligne))
