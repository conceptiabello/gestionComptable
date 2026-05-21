SYSCOHADA_PLAN = {
    "CLASSE 1": {
        "title": "Comptes de ressources durables",
        "accounts": {
            "10": "Capital",
            "11": "Réserves",
            "12": "Report à nouveau",
            "13": "Résultat net de l'exercice",
            "14": "Subventions d'investissement",
            "16": "Emprunts et dettes assimilées"
        }
    },
    "CLASSE 2": {
        "title": "Comptes d'actif immobilisé",
        "accounts": {
            "21": "Immobilisations incorporelles",
            "22": "Terrains",
            "23": "Bâtiments, installations techniques",
            "24": "Matériel, mobilier et actifs biologiques",
            "25": "Avances et acomptes versés sur immobilisations"
        }
    },
    "CLASSE 3": {
        "title": "Comptes de stocks",
        "accounts": {
            "31": "Marchandises",
            "32": "Matières premières et fournitures liées",
            "33": "En-cours de production de biens",
            "35": "Produits finis",
            "37": "Stocks en cours de route"
        }
    },
    "CLASSE 4": {
        "title": "Comptes de tiers",
        "accounts": {
            "40": "Fournisseurs et comptes rattachés",
            "41": "Clients et comptes rattachés",
            "42": "Personnel",
            "43": "Organismes sociaux",
            "44": "État et collectivités publiques",
            "45": "Organismes internationaux",
            "47": "Débiteurs divers et Créditeurs divers"
        }
    },
    "CLASSE 5": {
        "title": "Comptes de trésorerie",
        "accounts": {
            "50": "Titres de placement",
            "51": "Valeurs à encaisser",
            "52": "Banques",
            "53": "Établissements financiers et assimilés",
            "57": "Caisse",
            "58": "Virements internes"
        }
    },
    "CLASSE 6": {
        "title": "Comptes de charges des activités ordinaires",
        "accounts": {
            "60": "Achats et variations de stocks",
            "61": "Transports",
            "62": "Services extérieurs A",
            "63": "Services extérieurs B",
            "64": "Impôts et taxes",
            "65": "Autres charges",
            "66": "Charges de personnel"
        }
    },
    "CLASSE 7": {
        "title": "Comptes de produits des activités ordinaires",
        "accounts": {
            "70": "Ventes",
            "71": "Subventions d'exploitation",
            "72": "Production immobilisée",
            "73": "Variations de stocks de produits",
            "75": "Autres produits"
        }
    },
    "CLASSE 8": {
        "title": "Comptes des autres charges et autres produits",
        "accounts": {
            "81": "Valeurs comptables des cessions d'immobilisations",
            "82": "Produits des cessions d'immobilisations",
            "83": "Charges Hors Activités Ordinaires (HAO)",
            "84": "Produits Hors Activités Ordinaires (HAO)"
        }
    },
    "CLASSE 9": {
        "title": "Comptes des engagements hors bilan et analytiques",
        "accounts": {
            "90": "Engagements obtenus",
            "91": "Engagements accordés",
            "92": "Comptes réfléchis",
            "93": "Comptes de charges par nature",
            "94": "Comptes de produits par nature"
        }
    }
}

# Mapping simplifié pour l'IA (Comptes de base pour les tests)
SYSCOHADA_ACCOUNTS = {
    "4011": "Fournisseurs, dettes en compte (Exploitation)",
    "4111": "Clients, créances en compte (Ventes)",
    "4452": "TVA récupérable sur achats",
    "4431": "TVA facturée sur ventes",
    "6011": "Achats de marchandises",
    "641": "Charges de personnel (Salaires)",
    "7011": "Ventes de marchandises",
    "5211": "Banque",
    "5711": "Caisse"
}

IMPUTATION_MODELS = {
    "facture_achat": {"debit": ["6011", "4452"], "credit": ["4011"]},
    "facture_vente": {"debit": ["4111"], "credit": ["7011", "4431"]},
    "fiche_paie": {"debit": ["66"], "credit": ["42", "43", "44"]}
}
