"""Backend tests for PARIS Compliance AI - iteration 2
Covers: /api/files/*, /api/reports/analyze-pdf, /api/ships/{id}/photo,
        /api/ships/{id}/certificates, /api/reports/{id}/deficiencies/{i}/evidence
"""
import os
import io
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://maritime-tech-hub.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = ("admin@fleetms.com", "Fleet@2026")
CAPTAIN = ("captain@fleetms.com", "Captain@2026")


# --- Fixtures --------------------------------------------------------
def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=15)
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="session")
def admin_token():
    return _login(*ADMIN)


@pytest.fixture(scope="session")
def captain_token():
    return _login(*CAPTAIN)


@pytest.fixture(scope="session")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="session")
def captain_headers(captain_token):
    return {"Authorization": f"Bearer {captain_token}"}


@pytest.fixture(scope="session")
def a_ship_id(admin_headers):
    r = requests.get(f"{API}/ships", headers=admin_headers, timeout=15)
    assert r.status_code == 200
    ships = r.json()
    assert len(ships) > 0
    return ships[0]["id"]


# --- Files: upload / retrieve / list / delete ------------------------
class TestFiles:
    def test_upload_txt(self, admin_headers):
        content = b"TEST_upload sample content"
        files = {"file": ("test_upload.txt", content, "text/plain")}
        data = {"purpose": "other"}
        r = requests.post(f"{API}/files/upload", headers=admin_headers, files=files, data=data, timeout=15)
        assert r.status_code == 200, r.text
        j = r.json()
        for k in ("id", "filename", "mime", "size", "url"):
            assert k in j
        assert j["mime"] == "text/plain"
        assert j["size"] == len(content)
        assert j["url"] == f"/api/files/{j['id']}"
        pytest.file_id_txt = j["id"]

    def test_retrieve_file(self, admin_headers):
        fid = pytest.file_id_txt
        r = requests.get(f"{API}/files/{fid}", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        assert "text/plain" in r.headers.get("content-type", "")
        assert b"TEST_upload sample content" in r.content

    def test_reject_zip_mime(self, admin_headers):
        files = {"file": ("evil.zip", b"PK\x03\x04zip", "application/zip")}
        r = requests.post(f"{API}/files/upload", headers=admin_headers, files=files, data={"purpose": "other"}, timeout=15)
        assert r.status_code == 415, r.text

    def test_reject_oversize(self, admin_headers):
        big = b"x" * (16 * 1024 * 1024)  # 16 MB
        files = {"file": ("big.txt", big, "text/plain")}
        r = requests.post(f"{API}/files/upload", headers=admin_headers, files=files, data={"purpose": "other"}, timeout=60)
        assert r.status_code == 413, f"expected 413 got {r.status_code} {r.text[:200]}"

    def test_get_missing_file_404(self, admin_headers):
        r = requests.get(f"{API}/files/nonexistent-id-xyz", headers=admin_headers, timeout=15)
        assert r.status_code == 404

    def test_captain_cannot_delete_admin_file(self, captain_headers):
        # captain tries to delete admin's file -> 403
        r = requests.delete(f"{API}/files/{pytest.file_id_txt}", headers=captain_headers, timeout=15)
        assert r.status_code == 403, r.text

    def test_admin_can_delete_own_file(self, admin_headers):
        r = requests.delete(f"{API}/files/{pytest.file_id_txt}", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        # verify gone
        r2 = requests.get(f"{API}/files/{pytest.file_id_txt}", headers=admin_headers, timeout=10)
        assert r2.status_code == 404

    def test_fleet_manager_can_delete_others_file(self, admin_headers, captain_headers):
        # captain uploads
        files = {"file": ("captain_note.txt", b"TEST_captain owned file", "text/plain")}
        r = requests.post(f"{API}/files/upload", headers=captain_headers, files=files,
                          data={"purpose": "other"}, timeout=15)
        assert r.status_code == 200
        fid = r.json()["id"]
        # admin (fleet_manager) deletes it -> 200
        r2 = requests.delete(f"{API}/files/{fid}", headers=admin_headers, timeout=15)
        assert r2.status_code == 200


# --- analyze-pdf -----------------------------------------------------
class TestAnalyzePdf:
    def test_analyze_txt_ok(self, admin_headers, a_ship_id):
        sample = (
            b"PORT STATE CONTROL INSPECTION - PARIS MOU\n"
            b"Vessel: TEST_MV Sample | Port: Antwerp | Inspector: T. Tester\n"
            b"Findings:\n"
            b"1. Fire dampers not maintained.\n"
            b"2. EEBD expired 2 units.\n"
            b"3. Oil Record Book entries missing 5 days.\n"
            b"4. Lifeboat davit brake worn.\n"
        )
        files = {"file": ("psc.txt", sample, "text/plain")}
        data = {"ship_id": a_ship_id, "inspection_type": "PSC", "port": "Antwerp", "inspector": "T. Tester"}
        r = requests.post(f"{API}/reports/analyze-pdf", headers=admin_headers,
                          files=files, data=data, timeout=90)
        assert r.status_code == 200, r.text
        j = r.json()
        for k in ("id", "risk_score", "risk_level", "deficiencies", "source_file_id", "source_file_url"):
            assert k in j, f"missing key {k}"
        assert isinstance(j["deficiencies"], list)
        pytest.report_id_pdf = j["id"]
        pytest.ship_id_used = a_ship_id
        pytest.source_file_id = j["source_file_id"]

        # persisted
        r2 = requests.get(f"{API}/reports?ship_id={a_ship_id}", headers=admin_headers, timeout=15)
        assert r2.status_code == 200
        ids = [x["id"] for x in r2.json()]
        assert j["id"] in ids

    def test_reject_png(self, admin_headers, a_ship_id):
        # 1x1 PNG
        png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
               b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
               b"\x00\x01\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")
        files = {"file": ("t.png", png, "image/png")}
        data = {"ship_id": a_ship_id}
        r = requests.post(f"{API}/reports/analyze-pdf", headers=admin_headers,
                          files=files, data=data, timeout=30)
        assert r.status_code == 415, r.text


# --- Ship photo & certificates ---------------------------------------
def _tiny_png_bytes():
    return (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
            b"\x00\x01\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")


class TestShipMedia:
    def test_upload_ship_photo(self, admin_headers, a_ship_id):
        files = {"file": ("ship.png", _tiny_png_bytes(), "image/png")}
        r = requests.post(f"{API}/ships/{a_ship_id}/photo", headers=admin_headers, files=files, timeout=15)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("photo_url", "").startswith("/api/files/")
        # verify persisted
        r2 = requests.get(f"{API}/ships/{a_ship_id}", headers=admin_headers, timeout=15)
        assert r2.status_code == 200
        assert r2.json().get("photo_url", "").startswith("/api/files/")

    def test_add_and_delete_certificate(self, admin_headers, a_ship_id):
        files = {"file": ("iopp.txt", b"TEST_IOPP certificate contents", "text/plain")}
        data = {"name": "IOPP"}
        r = requests.post(f"{API}/ships/{a_ship_id}/certificates", headers=admin_headers,
                          files=files, data=data, timeout=15)
        assert r.status_code == 200, r.text
        cert = r.json()
        assert cert["name"] == "IOPP"
        cert_id = cert["id"]

        # verify present in ship doc
        r2 = requests.get(f"{API}/ships/{a_ship_id}", headers=admin_headers, timeout=15)
        certs = r2.json().get("certificates", [])
        assert any(c["id"] == cert_id for c in certs), certs

        # delete
        r3 = requests.delete(f"{API}/ships/{a_ship_id}/certificates/{cert_id}",
                             headers=admin_headers, timeout=15)
        assert r3.status_code == 200

        # verify removed
        r4 = requests.get(f"{API}/ships/{a_ship_id}", headers=admin_headers, timeout=15)
        certs2 = r4.json().get("certificates", [])
        assert not any(c["id"] == cert_id for c in certs2)


# --- Deficiency evidence ---------------------------------------------
class TestDeficiencyEvidence:
    def _ensure_report(self, admin_headers):
        # Reuse if already created; otherwise create a fresh one
        if getattr(pytest, "report_id_pdf", None):
            return pytest.report_id_pdf, pytest.ship_id_used
        r = requests.get(f"{API}/ships", headers=admin_headers, timeout=15)
        ship_id = r.json()[0]["id"]
        sample = b"PSC report: fire dampers stuck. EEBD expired. ORB missing entries. Lifeboat brake worn."
        files = {"file": ("psc.txt", sample, "text/plain")}
        data = {"ship_id": ship_id, "inspection_type": "PSC", "port": "X", "inspector": "Y"}
        rr = requests.post(f"{API}/reports/analyze-pdf", headers=admin_headers,
                           files=files, data=data, timeout=90)
        assert rr.status_code == 200, rr.text
        j = rr.json()
        pytest.report_id_pdf = j["id"]
        pytest.ship_id_used = ship_id
        return j["id"], ship_id

    def test_attach_valid_evidence(self, admin_headers):
        report_id, ship_id = self._ensure_report(admin_headers)
        files = {"file": ("evidence.png", _tiny_png_bytes(), "image/png")}
        r = requests.post(f"{API}/reports/{report_id}/deficiencies/0/evidence",
                          headers=admin_headers, files=files, timeout=15)
        assert r.status_code == 200, r.text
        ev = r.json()
        assert ev["mime"] == "image/png"
        assert ev["url"].startswith("/api/files/")

        # fetch ship, find that report, verify evidence array
        r2 = requests.get(f"{API}/ships/{ship_id}", headers=admin_headers, timeout=15)
        assert r2.status_code == 200
        reports = r2.json().get("reports", [])
        rep = next((x for x in reports if x["id"] == report_id), None)
        assert rep is not None
        defs = rep.get("deficiencies", [])
        assert len(defs) > 0
        ev_list = defs[0].get("evidence", [])
        assert any(e["id"] == ev["id"] for e in ev_list)

    def test_invalid_deficiency_index(self, admin_headers):
        report_id, _ = self._ensure_report(admin_headers)
        files = {"file": ("evidence.png", _tiny_png_bytes(), "image/png")}
        r = requests.post(f"{API}/reports/{report_id}/deficiencies/999/evidence",
                          headers=admin_headers, files=files, timeout=15)
        assert r.status_code == 400, r.text
