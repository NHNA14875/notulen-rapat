"""Bantuan test: login dengan akun dummy (Fase 6b: semua endpoint data wajib login)."""
USERNAME_DUMMY = "penguji.dummy"
SANDI_DUMMY = "sandi-dummy-123"


def pastikan_akun(username: str = USERNAME_DUMMY, sandi: str = SANDI_DUMMY) -> None:
    from app import akun

    try:
        akun.tambah(username, sandi)
    except akun.AkunError:  # sudah ada
        pass


def masuk(client, username: str = USERNAME_DUMMY, sandi: str = SANDI_DUMMY):
    pastikan_akun(username, sandi)
    r = client.post("/api/auth/masuk", json={"username": username, "sandi": sandi})
    assert r.status_code == 200, r.text
    return client
