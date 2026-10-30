from datetime import date, timedelta

from briefing.kurallar import ONEM, Fotograf, form_durumu, olaylar, sure_durumu


B = date(2026, 10, 30)


def f(**k):
    taban = dict(taken_on=date(2026, 10, 29), club_id=1, contract_until=date(2028, 6, 30), is_active=True,
                 market_value_eur=10_000_000, injury_key=None, injury_from=None, injury_until=None,
                 form_state="normal", minutes_state="regular")
    return Fotograf(**{**taban, **k})


def turler(eski, yeni):
    return [o.type for o in olaylar(eski, yeni, B)]


def test_degisiklik_yoksa_olay_yok():
    assert olaylar(f(), f(taken_on=B), B) == []


def test_yeni_sakatlik():
    o = olaylar(f(), f(injury_key="2026-10-28|Knee injury", injury_from=date(2026, 10, 28),
                      injury_until=date(2026, 11, 18)), B)
    assert [(x.type, x.happened_on, x.dedup_key) for x in o] == [
        ("injury_new", date(2026, 10, 28), "injury_new:2026-10-28|Knee injury")]
    assert o[0].details == {"injury_raw": "Knee injury", "until": "2026-11-18"}


def test_yeni_sakatlik_donus_tarihi_yok():
    o = olaylar(f(), f(injury_key="2026-10-28|Knock", injury_from=date(2026, 10, 28)), B)
    assert o[0].details == {"injury_raw": "Knock", "until": None}


def test_onceki_sakatliktan_farkli_yeni_sakatlik():
    eski = f(injury_key="2026-09-01|Groin strain", injury_from=date(2026, 9, 1))
    yeni = f(injury_key="2026-10-28|Knee injury", injury_from=date(2026, 10, 28))
    assert turler(eski, yeni) == ["injury_new"]


def test_donus_ve_sure():
    eski = f(injury_key="2026-09-29|Hamstring", injury_from=date(2026, 9, 29), injury_until=date(2026, 10, 25))
    o = olaylar(eski, f(), B)
    assert [(x.type, x.dedup_key) for x in o] == [("injury_return", "injury_return:2026-09-29|Hamstring:2026-10-30")]
    assert o[0].details == {"days": 31, "injury_raw": "Hamstring", "key": "2026-09-29|Hamstring",
                            "until": "2026-10-25"}


def test_donuldu_sanilan_sakatlik_yeniden_acilinca_uzadi():
    # TM'nin tahmini dönüşü (29.10) geçti, "döndü" yazıldı; ertesi gün TM 15.11'e attı
    yeni = f(injury_key="2026-10-01|Hamstring", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 15))
    o = olaylar(f(), yeni, B, {"2026-10-01|Hamstring": "2026-10-29"})
    assert [(x.type, x.dedup_key) for x in o] == [
        ("injury_extended", "injury_extended:2026-10-01|Hamstring:2026-11-15")]
    assert o[0].details == {"from": "2026-10-29", "to": "2026-11-15", "injury_raw": "Hamstring"}

    # Başka bir sakatlığın dönüşü bunu etkilemez
    assert turler(f(), yeni) == ["injury_new"]


def test_uzama_esigi():
    eski = f(injury_key="k|x", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 1))
    assert olaylar(eski, f(injury_key="k|x", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 7)), B) == []
    o = olaylar(eski, f(injury_key="k|x", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 8)), B)
    assert [(x.type, x.dedup_key) for x in o] == [("injury_extended", "injury_extended:k|x:2026-11-08")]
    assert o[0].details == {"from": "2026-11-01", "to": "2026-11-08"}


def test_sozlesme_esigi_eski_fotograf_tarihine_gore():
    # Bitiş değişmese de eski fotoğraf günü 184, bugün 183 gün kaldıysa bir kez tetiklenir
    bitis = B + timedelta(days=183)
    o = olaylar(f(contract_until=bitis), f(contract_until=bitis, taken_on=B), B)
    assert [(x.type, x.details) for x in o] == [("contract_expiring", {"until": bitis.isoformat(), "days": 183})]
    # Zaten eşiğin altındaysa tekrar etmez
    assert olaylar(f(contract_until=bitis, taken_on=B), f(contract_until=bitis, taken_on=B + timedelta(days=1)),
                   B + timedelta(days=1)) == []


def test_sozlesme_uzatildi():
    o = olaylar(f(), f(contract_until=date(2030, 6, 30)), B)
    assert [(x.type, x.details) for x in o] == [("contract_extended", {"from": "2028-06-30", "to": "2030-06-30"})]
    assert olaylar(f(), f(contract_until=date(2027, 6, 30)), B) == []                # geri kayma olay değil


def test_kulup_degisimi_sozlesme_uzatmasi_sayilmaz():
    o = olaylar(f(), f(club_id=2, contract_until=date(2030, 6, 30)), B)
    assert [(x.type, x.details, x.dedup_key) for x in o] == [
        ("club_change", {"from_club_id": 1, "to_club_id": 2}, "club_change:2:2026-10-30")]
    assert olaylar(f(club_id=None), f(club_id=2), B) == []                            # eski bilinmiyorsa olay yok


def test_aktiflik():
    assert turler(f(), f(is_active=False)) == ["inactive"]
    assert olaylar(f(is_active=False), f(), B) == []


def test_deger_yuzde_ve_sinir():
    assert olaylar(f(), f(market_value_eur=10_900_000), B) == []
    o = olaylar(f(), f(market_value_eur=11_000_000), B)[0]
    assert o.type == "value_change" and o.details == {"from": 10_000_000, "to": 11_000_000, "pct": 10}
    assert olaylar(f(), f(market_value_eur=8_500_000), B)[0].details["pct"] == -15
    assert olaylar(f(market_value_eur=None), f(), B) == []


def test_form_ve_sure_gecisleri():
    yeni = f(form_state="high", form_last5=7.9, form_season=7.1, last_match_on=date(2026, 10, 27))
    o = olaylar(f(), yeni, B)
    assert [(x.type, x.happened_on, x.details) for x in o] == [
        ("form_up", date(2026, 10, 27), {"last5": 7.9, "season": 7.1})]
    assert turler(f(), f(form_state="low")) == ["form_down"]
    assert olaylar(f(form_state="high"), f(form_state="normal"), B) == []          # geri dönüş olay değil
    assert olaylar(f(form_state=None), f(form_state="low"), B) == []                # önceki bilinmiyorsa olay yok
    assert olaylar(f(), f(minutes_state="lost", minutes_last3=(0, 12, 0)), B)[0].details == {"minutes": [0, 12, 0]}
    assert olaylar(f(minutes_state=None), f(minutes_state="lost"), B) == []


def test_onem_sirasi():
    assert ONEM["injury_new"] < ONEM["club_change"] < ONEM["value_change"] < ONEM["form_up"]
    assert len(ONEM) == 11


def test_form_durumu():
    maclar = [(date(2026, 8, i + 1), 90, 7.0) for i in range(10)] + [(date(2026, 9, i + 1), 90, 8.0) for i in range(5)]
    durum, son5, sezon = form_durumu(maclar)      # sezon ortalaması son 5'i de içerir
    assert durum == "high" and son5 == 8.0 and round(sezon, 2) == 7.33
    assert form_durumu(maclar[:7])[0] is None                                       # 8 maçtan az
    assert form_durumu([(d, 30, r) for d, _, r in maclar])[0] is None               # 45 dk altı sayılmaz
    dusuk = [(date(2026, 8, i + 1), 90, 7.2) for i in range(10)] + [(date(2026, 9, i + 1), 90, 6.3) for i in range(5)]
    assert form_durumu(dusuk)[0] == "low"


def test_sure_durumu():
    gunler = [date(2026, 9, i) for i in range(1, 9)]
    dk = {g: 90 for g in gunler[:5]}
    assert sure_durumu(gunler, dk) == ("lost", (0, 0, 0))
    assert sure_durumu(gunler, {**dk, gunler[6]: 61})[0] == "regular"
    assert sure_durumu(gunler, {g: 90 for g in gunler[:3]})[0] is None             # önceden düzenli değil
    assert sure_durumu(gunler[:6], dk)[0] is None                                   # 8 maçtan az


def test_akla_yatkin_olmayan_deger_degisimi_olay_degil():
    # '€8.0M' → 8 gibi ayrıştırma hataları: 10 kattan büyük sıçrama gerçek değişim sayılmaz
    assert olaylar(f(), f(market_value_eur=8), B) == []
    assert olaylar(f(), f(market_value_eur=150_000_000), B) == []
    assert olaylar(f(), f(market_value_eur=1_000_000), B)[0].details["pct"] == -90
