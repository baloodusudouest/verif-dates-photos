"""3.4.1 — socle 0.12.5 (audit du 12/12/2026) : une adresse de programme inconnue répond 404, jamais la page d'accueil."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dates import MDP, app  # noqa: E402,F401 — fixture commune


@pytest.mark.parametrize("adresse", ["/api/nexiste-pas", "/api", "/api/a-traiter-v2/1", "/ha/nexiste-pas",
                                     "/externe/nexiste-pas"])
def test_adresse_de_programme_inconnue_repond_404(app, adresse):
    c = app.app.test_client()
    r = c.get(adresse)
    assert r.status_code == 404, adresse
    assert r.json()["detail"] == "Adresse inconnue."


def test_route_d_interface_en_dernier(app):
    """La garde ne masque aucune vraie route : la route d'interface reste la dernière déclarée."""
    assert [getattr(r, "path", "") for r in app.app.routes][-1] == "/{chemin:path}"
