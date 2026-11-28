"""İstemci IP'si: giriş sınırı anahtarı gerçek adrese dayansın (vekil arkasında da)."""


def istemci_ip(request):
    """uvicorn --proxy-headers (+ --forwarded-allow-ips) request.client.host'u gerçek istemci adresine çevirir;
    X-Forwarded-For ayrıştırması orada yapılır, burada ikinci kez yapılmaz."""

    return request.client.host if request.client else "?"
