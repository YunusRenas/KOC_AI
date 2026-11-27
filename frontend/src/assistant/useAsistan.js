import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { useOturum } from "../auth/Oturum";
import { EN_FAZLA, gecmisAnahtari, gecmisiCoz } from "./gecmis";

// Sohbet bu tarayıcıda saklanır (son 50 mesaj + sohbet bağlamı). Hesaplar gelince (Aşama 10)
// sunucuya taşınabilir.
const EN_UZUN_SORU = 500;
const BOS = { mesajlar: [], baglam: {} };

// Hesaplardan önceki, kullanıcıya özel olmayan geçmiş anahtarı bir kez temizlenir
try {
  localStorage.removeItem("koc-asistan");
} catch {
  /* depolama kapalı olabilir */
}

function oku(anahtar) {
  try {
    return gecmisiCoz(localStorage.getItem(anahtar));
  } catch {
    return BOS;                 // depolama kapalı: boş sohbetle başla
  }
}

function yaz(anahtar, durum) {
  try {
    localStorage.setItem(anahtar, JSON.stringify(durum));
  } catch {
    /* gizli pencerede depolama kapalı olabilir: sohbet yalnız bu oturumda kalır */
  }
}

let sayac = 0;
const yeniId = () => `${Date.now()}-${sayac++}`;
const ekle = (mesajlar, mesaj) => [...mesajlar, { id: yeniId(), ...mesaj }].slice(-EN_FAZLA);

// mesaj: { id, rol: "kullanici" | "asistan" | "hata", metin?, cevap?, logId?, soru?, resolve?, puan? }
export function useAsistan({ sayfa }) {
  const { i18n } = useTranslation();
  const { kullanici } = useOturum();
  const anahtar = gecmisAnahtari(kullanici?.id);
  const [durum, setDurum] = useState(() => oku(anahtar));
  const [bekliyor, setBekliyor] = useState(false);

  useEffect(() => yaz(anahtar, durum), [anahtar, durum]);

  // gorunen: kullanıcı balonunda soru yerine gösterilecek metin (ör. seçilen oyuncunun adı)
  async function gonder(metin, { resolve, gorunen } = {}) {
    const soru = metin.trim();
    if (!soru || soru.length > EN_UZUN_SORU || bekliyor) return;

    setDurum((d) => ({ ...d, mesajlar: ekle(d.mesajlar, { rol: "kullanici", metin: gorunen ?? soru }) }));
    setBekliyor(true);

    try {
      const r = await api.assistantAsk(soru, {
        ...durum.baglam,
        lang: i18n.language === "en" ? "en" : "tr",
        my_club_id: kullanici?.my_club?.id,
        page: sayfa ?? undefined,
        resolve,
      });
      setDurum((d) => ({
        baglam: r.context ?? {},
        mesajlar: ekle(d.mesajlar, { rol: "asistan", cevap: r.answer, logId: r.log_id, soru }),
      }));
    } catch {
      setDurum((d) => ({ ...d, mesajlar: ekle(d.mesajlar, { rol: "hata", soru, resolve }) }));
    } finally {
      setBekliyor(false);
    }
  }

  // Son hata mesajını ve onu doğuran soruyu kaldırıp aynı soruyu yeniden gönderir
  function tekrarDene() {
    const son = durum.mesajlar.at(-1);
    if (son?.rol !== "hata") return;
    setDurum((d) => ({ ...d, mesajlar: d.mesajlar.slice(0, -2) }));
    gonder(son.soru, { resolve: son.resolve });
  }

  // 👍/👎: seçim geçmişte saklanır; gönderim hatası sohbeti bölmez
  function puanla(mesaj, puan, { reason, note } = {}) {
    setDurum((d) => ({ ...d, mesajlar: d.mesajlar.map((m) => (m.id === mesaj.id ? { ...m, puan } : m)) }));
    api.assistantFeedback({ log_id: mesaj.logId, rating: puan, reason, note: note || undefined }).catch(() => {});
  }

  function yeniSohbet() {
    setDurum(BOS);
  }

  return { mesajlar: durum.mesajlar, bekliyor, gonder, tekrarDene, yeniSohbet, puanla };
}
