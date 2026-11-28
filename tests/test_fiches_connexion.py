"""3.4.0 : fiches « Connexion » communes (contrat 3, socle 0.11) : /api/maison/services et « Vérifier » pour Immich."""
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dates import MDP, app  # noqa: E402,F401 — fixture commune


class _Rep:
    def __init__(self, statut, corps):
        self.status_code, self._corps = statut, corps

    def json(self):
        return self._corps


def _connecte(app):
    c = TestClient(app.app)
    assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
    return c


def test_services_demande_une_session(app):
    app.SERVICES._dernier.clear()
    assert TestClient(app.app).get("/api/maison/services").status_code == 401


def test_fiche_immich_pas_reliee_sans_reglage(app, monkeypatch):
    from app import reglages as R
    monkeypatch.setattr(R, "IMMICH_URL", "")
    c = _connecte(app)
    d = c.get("/api/maison/services").json()
    assert d["contrat"] == 3 and d["appli"] == "verif-dates-photos"
    (immich,) = d["services"]
    assert immich["id"] == "immich" and immich["etat"] == "pas_relie"


def test_verifier_immich_lit_le_nombre_sans_rien_ecrire(app, monkeypatch):
    from app import immich as I
    from app import reglages as R
    monkeypatch.setattr(R, "IMMICH_URL", "http://immich.test")
    monkeypatch.setattr(R, "IMMICH_API_KEY", "cle-essai")
    monkeypatch.setattr(R, "IMMICH_ROOT", "/photos")
    appels = []

    def get(url, headers=None, timeout=None):
        appels.append(("GET", url))
        return _Rep(200, {"total": 1234})

    def post(*a, **k):
        raise AssertionError("Vérifier ne doit rien écrire")
    monkeypatch.setattr(I.requests, "get", get)
    monkeypatch.setattr(I.requests, "post", post)
    app.SERVICES._dernier.clear()
    c = _connecte(app)
    r = c.post("/api/maison/services/immich/verifier").json()
    assert r["etat"] == "repond" and "1234" in (r.get("detail") or r.get("message") or str(r))
    assert appels == [("GET", "http://immich.test/api/assets/statistics")]
    monkeypatch.setattr(I.requests, "get", lambda *a, **k: _Rep(401, {}))
    app.SERVICES._dernier.clear()                    # le résultat récent est réutilisé quelques secondes (socle)
    r = c.post("/api/maison/services/immich/verifier").json()
    assert r["etat"] == "ne_repond_pas"
