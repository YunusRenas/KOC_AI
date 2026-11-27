import base64
import hashlib
import hmac
import secrets

_N, _R, _P = 16384, 8, 1
_ALFABE = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MIN_UZUNLUK = 10


def _scrypt(sifre: str, tuz: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(sifre.encode("utf-8"), salt=tuz, n=n, r=r, p=p, maxmem=64 * 1024 * 1024, dklen=32)


def ozet(sifre: str) -> str:
    tuz = secrets.token_bytes(16)
    ham = _scrypt(sifre, tuz, _N, _R, _P)
    return "scrypt${}${}${}${}${}".format(
        _N, _R, _P, base64.b64encode(tuz).decode(), base64.b64encode(ham).decode())


def dogru_mu(sifre: str, ozet: str) -> bool:
    try:
        ad, n, r, p, tuz, ham = ozet.split("$")
        if ad != "scrypt":
            return False
        beklenen = base64.b64decode(ham)
        hesap = _scrypt(sifre, base64.b64decode(tuz), int(n), int(r), int(p))
    except (ValueError, TypeError, AttributeError):
        return False
    return hmac.compare_digest(hesap, beklenen)


def gecici() -> str:
    return "".join(secrets.choice(_ALFABE) for _ in range(12))


def kural_hatasi(sifre: str) -> str | None:
    return "too_short" if len(sifre) < MIN_UZUNLUK else None
