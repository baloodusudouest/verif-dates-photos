"""Tests d'écran (2.0.0, repris en 3.0.0 pour l'interface Svelte) : l'interface garde ses gestes. Sur PC et sur téléphone, avec une
petite Pellicule de vrais fichiers. Le parcours qui compte : corriger un dossier, puis vérifier
que la date est bien dans le fichier."""
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
RACINE = Path(__file__).resolve().parents[2]
pytestmark = [pytest.mark.skipif(not shutil.which("exiftool"), reason="exiftool absent"),
              pytest.mark.skipif(not (RACINE / "app" / "static" / "index.html").exists(), reason="interface non compilée")]


@pytest.fixture(params=["pc", "telephone"])
def page(request, tmp_path):
    """Un outil neuf par test : ces tests écrivent dans des fichiers."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, "tests/interface/serveur.py", str(tmp_path), str(port)], cwd=RACINE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(300):
        if (tmp_path / "pret").exists():
            break
        time.sleep(0.1)
    else:
        proc.terminate()
        pytest.fail("L'outil de démonstration n'a pas démarré.")
    time.sleep(0.6)
    mobile = request.param == "telephone"
    with playwright.sync_playwright() as p:
        nav = p.chromium.launch()
        ctx = nav.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1280, "height": 860},
                              is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        erreurs = []
        pg.on("pageerror", lambda e: erreurs.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        pg.goto(f"http://127.0.0.1:{port}/")
        pg.get_by_label(re.compile("Mot de passe")).fill("essai-ephemeride")
        pg.get_by_role("button", name="Se connecter").click()
        pg.wait_for_selector("nav.rail")
        pg.dossier = tmp_path
        yield pg
        assert not erreurs, erreurs
        nav.close()
    proc.terminate()


def test_20_rail_tuiles_et_sections(page):
    rail = page.locator("nav.rail a")
    assert [a.get_attribute("aria-label") for a in rail.all()] == ["À traiter", "Corrigées", "Connexion", "Réglages"]
    tuiles = page.locator("#tuiles .tuile")
    assert tuiles.count() == 7 and tuiles.first.get_attribute("aria-pressed") == "true"
    cartes = page.locator("#f .card")
    total = cartes.count()
    assert total == 4 and int(tuiles.first.locator(".chiffre").inner_text()) == total
    page.locator("#tuiles .tuile", has_text="Sans date").click()                      # une tuile filtre, comme l'ancien menu
    assert page.locator("#f .card:visible").count() == 1
    page.locator("#tuiles .tuile", has_text="Tout").click()
    assert page.locator("#f .card:visible").count() == total
    page.locator("nav.rail a[aria-label='Connexion']").click()
    page.get_by_role("heading", name="La Pellicule").wait_for()
    assert not page.locator("#f").is_visible()
    page.locator("nav.rail a[aria-label='Réglages']").click()
    page.get_by_role("link", name="Télécharger corrections.csv").wait_for()
    page.locator("nav.rail a[aria-label='Corrigées']").click()
    page.get_by_role("heading", name="Corrigées").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def test_20_corriger_un_dossier_ecrit_la_date_dans_le_fichier(page):
    """Le chemin entre le clic et le fichier : appliquer la date du nom au dossier, corriger, relire."""
    fichier = page.dossier / "photos" / "Pellicule" / "2019" / "2019-07-14 Mariage" / "IMG_20190714_161500.jpg"
    lire = lambda: subprocess.run(["exiftool", "-s3", "-DateTimeOriginal", str(fichier)], capture_output=True, text=True).stdout.strip()
    assert lire() == "2021:03:05 10:11:12"
    dossier = page.locator("[data-folder][data-nom='2019/2019-07-14 Mariage']")
    dossier.get_by_role("button", name=re.compile(r"^Date du nom")).click()
    assert "1 photo(s) réglée(s) et cochée(s)" in dossier.inner_text()               # le dossier se replie, comme avant
    page.get_by_role("button", name="Corriger la sélection").click()                 # la confirmation est acceptée
    page.wait_for_function("document.querySelector('nav.rail') && !document.querySelector('#prog:not([hidden])')", timeout=30000)
    for _ in range(60):
        if lire() == "2019:07:14 16:15:00":
            break
        time.sleep(0.25)
    assert lire() == "2019:07:14 16:15:00"
    # le message du journal (long chemin) ne doit pas élargir la page sur iPhone
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    page.locator("nav.rail a[aria-label='Corrigées']").click()
    page.locator("#corrigees .card", has_text="IMG_20190714_161500.jpg").wait_for()
    page.goto(page.url.split("#")[0] + "#corrigees")                                  # l'adresse garde la section
    page.reload()
    page.locator("#corrigees .card", has_text="IMG_20190714_161500.jpg").wait_for()


def test_30_choix_coherence_filtre_et_validation(page):
    """3.0.0 : les gestes de la carte et du dossier, sans écrire de date."""
    carte = page.locator("#f .card", has_text="IMG_20110502_101010.jpg")              # à trancher : nom ≠ dossier
    carte.get_by_role("button", name=re.compile(r"^Nom \(")).click()
    assert carte.get_by_role("checkbox").is_checked()                                  # choisir coche la photo
    assert "hors de la période des autres photos" in carte.inner_text()                # 2011 dans un dossier de 2008
    page.locator("#tuiles .tuile", has_text="Hors période des voisines").click()
    assert page.locator("#f .card").count() == 1
    page.reload()                                                                      # le filtre est gardé…
    page.wait_for_selector("#tuiles")
    assert page.locator("#tuiles .tuile[aria-pressed='true']").inner_text().endswith("Hors période des voisines")
    assert page.locator("#f .card").count() == 0                                       # …mais pas le choix non envoyé
    page.locator("#tuiles .tuile", has_text="Tout").click()
    plage = page.locator("[data-folder][data-nom='2008/2008-08-10 Plage']")
    plage.get_by_role("button", name="Les dates des photos sont bonnes").click()        # confirmation acceptée
    page.locator("[data-folder][data-nom='2008/2008-08-10 Plage']").wait_for(state="detached")
    page.locator("nav.rail a[aria-label='Corrigées']").click()
    page.locator("#corrigees .card").first.wait_for()
    assert page.locator("#corrigees .card").count() == 2                               # validées sans modification
    assert "dates validées telles quelles" in page.locator("#corrigees").inner_text()


def test_32_reglages_et_restaurer(page):
    """3.2.0 : la tolérance se règle dans Réglages, et « Restaurer » montre puis applique une sauvegarde de l'Anneau."""
    page.locator("nav.rail a[aria-label='Réglages']").click()
    reglages = page.locator("#reglages")
    champ = reglages.locator("input[name='tolerance_jours']")
    champ.wait_for()
    assert champ.input_value() == "1"
    assert reglages.locator("input[name='sous_dossier']").input_value() == "Pellicule"
    champ.fill("3")
    reglages.get_by_role("button", name="Enregistrer").click()
    reglages.get_by_role("status").wait_for()
    assert "Réglages enregistrés" in reglages.get_by_role("status").inner_text()
    dossier = reglages.locator("input[name='sous_dossier']")
    dossier.fill("../dehors")
    reglages.get_by_role("button", name="Enregistrer").click()
    assert "sans « .. »" in reglages.get_by_role("alert").inner_text()          # refus clair, sans erreur de page
    dossier.fill("Pellicule")
    restaurer = page.locator("#restaurer")
    restaurer.get_by_role("button", name="Voir les sauvegardes").click()
    restaurer.locator("li", has_text="Tolérance").wait_for()
    assert "3 → 2" in restaurer.locator("li", has_text="Tolérance").inner_text()
    restaurer.get_by_role("button", name="Restaurer", exact=True).click()       # confirmation acceptée
    restaurer.get_by_role("status").wait_for()
    assert "1 réglage(s) restauré(s)" in restaurer.get_by_role("status").inner_text()
    assert champ.input_value() == "2"
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def test_40_lien_de_l_anneau_ouvre_la_tuile(page):
    """3.5.0 (contrat 4) : « #/a-traiter?tuile=<id> » ouvre l'écran « À traiter » et la tuile existe."""
    page.goto(page.url.split("#")[0] + "#/a-traiter?tuile=sans-date")
    page.reload()
    page.wait_for_selector("#tuiles")
    assert page.locator("nav.rail a[aria-current='page']").get_attribute("aria-label") == "À traiter"
    for ident in ("ecart", "sans-date", "a-trancher", "extension", "abime"):
        assert page.locator(f"#tuiles #{ident}").count() == 1
    assert page.locator("#sans-date").get_attribute("aria-pressed") == "true"          # le filtre de la tuile s'ouvre


def test_350_liste_de_plus_de_cinq_elements_repliee_puis_ouverte(page):
    """3.6.0 : Corrigées : un dossier de 7 photos corrigées (état simulé par le navigateur) est replié au départ, avec son
    nombre ; un clic sur l'en-tête l'ouvre, un second le referme ; rien n'est gardé après un rechargement. Un dossier de
    2 photos reste ouvert."""
    def etat_simule(route):
        rep = route.fetch()
        e = rep.json()
        photo = lambda i: {"id": f"essai{i}", "name": f"IMG_{i}.jpg", "kind": "photo", "quand": "19/12/2026", "avant": "2020-01-01",
                           "apres": "2019-07-14", "note": ""}
        e["corrigees"] = [{"nom": "2019/Grand dossier", "photos": [photo(i) for i in range(7)]},
                          {"nom": "2018/Petit dossier", "photos": [photo(i) for i in range(10, 12)]}]
        route.fulfill(response=rep, json=e)
    page.route("**/api/etat", etat_simule)
    page.reload()
    page.wait_for_selector("nav.rail")
    page.locator("nav.rail a[aria-label='Corrigées']").click()
    page.get_by_role("heading", name="Corrigées").wait_for()
    grand = page.locator("details[data-repliable]", has=page.locator("summary", has_text="Grand dossier"))
    petit = page.locator("details[data-repliable]", has=page.locator("summary", has_text="Petit dossier"))
    grand.wait_for()
    assert grand.locator("summary [aria-label$='éléments']").inner_text() == "7"
    assert not grand.evaluate("e => e.open") and not grand.locator(".card").first.is_visible()
    assert petit.evaluate("e => e.open") and petit.locator(".card").first.is_visible()   # 2 éléments : ouvert au départ
    grand.locator("summary").click()
    assert grand.evaluate("e => e.open") and grand.locator(".card").first.is_visible()
    grand.locator("summary").click()
    assert not grand.evaluate("e => e.open")
    grand.locator("summary").click()
    page.reload()                                                                        # aucune mémoire de l'état
    grand = page.locator("details[data-repliable]", has=page.locator("summary", has_text="Grand dossier"))
    grand.wait_for()
    assert not grand.evaluate("e => e.open")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    page.unroute("**/api/etat")
