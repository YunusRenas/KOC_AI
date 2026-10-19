# legacy/

Aktif API'nin (`api.py`) kullanmadığı eski dosyalar burada durur. Silinmediler; referans için saklanıyorlar.

- `scripts/main.py` — eski `input()` tabanlı komut satırı menüsü
- `scripts/test_*.py` — elle çalıştırılan deneme scriptleri (gerçek testler `tests/` altında)
- `scripts/debug_*.py`, `scripts/check_*.py` — geçici hata ayıklama scriptleri

Çalıştırmak gerekirse `backend/` klasöründen:

```
PYTHONPATH=. python legacy/scripts/main.py
```
