#!/usr/bin/env python3
"""Met à jour automatiquement certaines sections du README.

Lancé chaque nuit par .github/workflows/profile.yml (aucune librairie à installer).
Chaque section modifiée se trouve entre deux commentaires dans le README :
    <!-- NOM:START -->  ...contenu généré...  <!-- NOM:END -->

Pour tester en local :  python3 scripts/update_readme.py
"""

import json
import os
import re
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

USERNAME = os.environ.get("GITHUB_USER", "thomas370")
README = Path(__file__).resolve().parent.parent / "README.md"
TZ = ZoneInfo("Europe/Paris")

# 👉 À ajuster avec les vraies dates de ton contrat
DEBUT_ALTERNANCE = date(2025, 9, 1)
FIN_ALTERNANCE = date(2027, 8, 31)

NB_PROJETS = 5

EXCUSES = [
    "Ça marche sur ma machine.",
    "C'est pas un bug, c'est une fonctionnalité.",
    "Hier ça marchait, j'ai rien touché.",
    "C'est sûrement le cache.",
    "Le Wi-Fi a coupé pendant le push.",
    "J'ai juste changé une virgule…",
    "C'est la faute de Windows.",
    "C'est la faute de Linux, pour une fois.",
    "J'ai codé ça en rentrant d'un trail, plus d'oxygène au cerveau.",
    "C'est l'alternant. Ah… c'est moi l'alternant.",
    "Une mise à jour de VS Code a tout changé.",
    "Le ticket disait « urgent », pas « fonctionnel ».",
    "Problème entre la chaise et le clavier.",
    "Vous avez essayé de redémarrer ?",
    "J'ai suivi la doc. La doc avait tort.",
    "J'ai mis un try/except, donc techniquement ça marche.",
    "C'est pas cassé, c'est en maintenance.",
    "Commit de 2h du mat'. Erreur de débutant.",
    "Trackmania m'a appris qu'on peut toujours repartir du checkpoint.",
    "J'étais en tête-à-queue mental après une partie de Rocket League.",
]

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


# ---------------------------------------------------------------- outils

def api_github(url):
    """Appelle l'API GitHub (avec le token du workflow s'il est fourni)."""
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-readme-bot",
    })
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as reponse:
        return json.load(reponse)


def date_fr(d):
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def il_y_a(moment, maintenant):
    jours = (maintenant.date() - moment.date()).days
    if jours <= 0:
        return "aujourd'hui"
    if jours == 1:
        return "hier"
    if jours < 30:
        return f"il y a {jours} jours"
    if jours < 365:
        return f"il y a {jours // 30} mois"
    ans = jours // 365
    return f"il y a {ans} an{'s' if ans > 1 else ''}"


def barre(pourcent, largeur=20):
    plein = round(pourcent / 100 * largeur)
    return "█" * plein + "░" * (largeur - plein)


def remplacer(texte, nom, contenu):
    motif = re.compile(rf"(<!-- {nom}:START -->).*?(<!-- {nom}:END -->)", re.S)
    if not motif.search(texte):
        print(f"⚠️  Marqueurs {nom} introuvables dans le README, section ignorée")
        return texte
    return motif.sub(lambda m: f"{m.group(1)}\n{contenu}\n{m.group(2)}", texte)


# ---------------------------------------------------------------- sections

def section_alternance(aujourdhui):
    total = (FIN_ALTERNANCE - DEBUT_ALTERNANCE).days
    fait = min(max((aujourdhui - DEBUT_ALTERNANCE).days, 0), total)
    pourcent = fait / total * 100
    restant = (FIN_ALTERNANCE - aujourdhui).days
    if restant > 0:
        fin = f"Fin dans    {restant} jours ({date_fr(FIN_ALTERNANCE)})"
    else:
        fin = "Alternance terminée 🎉"
    return (
        "```text\n"
        f"Alternance  {barre(pourcent)}  {pourcent:.1f} %\n"
        f"{fin}\n"
        "```"
    )


def section_projets(maintenant):
    repos = api_github(
        f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=30"
    )
    repos = [
        r for r in repos
        if not r["fork"] and not r["archived"]
        and r["name"].lower() != USERNAME.lower()  # on ignore le repo du profil
    ][:NB_PROJETS]
    if not repos:
        return "_Rien pour l'instant… mais ça arrive !_"

    lignes = []
    for r in repos:
        pousse = datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")).astimezone(TZ)
        titre = f"[**{r['name']}**]({r['html_url']})"
        description = (r.get("description") or "").strip()
        details = []
        if r.get("language"):
            details.append(f"`{r['language']}`")
        if r.get("stargazers_count"):
            details.append(f"⭐ {r['stargazers_count']}")
        details.append(f"mis à jour {il_y_a(pousse, maintenant)}")
        ligne = f"- {titre}" + (f" — {description}" if description else "")
        lignes.append(f"{ligne}  \n  <sub>{' · '.join(details)}</sub>")
    return "\n".join(lignes)


def section_excuse(aujourdhui):
    excuse = EXCUSES[aujourdhui.toordinal() % len(EXCUSES)]
    return f"> 🐛 **Excuse du jour pour le commit cassé :** {excuse}"


def section_maj(aujourdhui):
    return (
        '<p align="center"><sub>🐍 Mis à jour automatiquement le '
        f"{date_fr(aujourdhui)} par un script Python</sub></p>"
    )


# ---------------------------------------------------------------- main

def main():
    maintenant = datetime.now(TZ)
    aujourdhui = maintenant.date()
    texte = README.read_text(encoding="utf-8")
    nouveau = texte

    nouveau = remplacer(nouveau, "ALTERNANCE", section_alternance(aujourdhui))
    nouveau = remplacer(nouveau, "EXCUSE", section_excuse(aujourdhui))
    nouveau = remplacer(nouveau, "MAJ", section_maj(aujourdhui))
    try:
        nouveau = remplacer(nouveau, "PROJETS", section_projets(maintenant))
    except Exception as erreur:  # API indisponible : on garde l'ancienne liste
        print(f"⚠️  Impossible de récupérer les projets ({erreur}), section inchangée")

    if nouveau != texte:
        README.write_text(nouveau, encoding="utf-8")
        print("✅ README mis à jour")
    else:
        print("Rien à changer")


if __name__ == "__main__":
    main()
