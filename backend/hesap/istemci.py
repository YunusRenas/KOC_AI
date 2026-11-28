"""İstemci IP'si: giriş sınırı anahtarı gerçek adrese dayansın (vekil arkasında da)."""


def ilk_guvenilir_ip(xff, uzak, guvenilir):
    """X-Forwarded-For zincirinden istemcinin gerçek adresini seçer.

    Doğrudan bağlanan `uzak` güvenilir değilse başlık yok sayılır (sahte olabilir).
    Güvenilirse zincir sağdan sola yürünür; güvenilir vekilleri atlayıp ilk güvenilmeyen
    adres istemcidir (soldaki girdileri istemci kendisi yazabilir). Hepsi güvenilirse en soldaki.
    """

    if uzak not in guvenilir or not xff:
        return uzak

    zincir = [parca.strip() for parca in xff.split(",") if parca.strip()]
    for adres in reversed(zincir):
        if adres not in guvenilir:
            return adres
    return zincir[0] if zincir else uzak


def istemci_ip(request):
    """uvicorn --proxy-headers ile request.client.host zaten gerçek adrestir (yalnız güvenilir vekilden)."""

    return request.client.host if request.client else "?"
