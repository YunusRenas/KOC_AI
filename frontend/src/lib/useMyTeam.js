import { useState } from "react";

import { api } from "../api/client";

const ANAHTAR = "koc-takimim";

// Panel gibi uzun ömürlü bileşenler her kullanımda taze okur (başka sayfada değişmiş olabilir)
export function kendiTakimim() {
  try {
    const deger = JSON.parse(localStorage.getItem(ANAHTAR));
    return deger?.id ? deger : null;
  } catch {
    return null; // gizli pencerede depolama kapalı olabilir
  }
}

// Sunucu da bilmeli: her sabahki hafif güncelleme kadroyu oradan alır (brifing, 8.6).
// Hata yutulur; açılışta Shell yeniden gönderir.
export function takimiSunucuyaBildir(takim) {
  api.briefingMyClub(takim?.id ?? null).catch(() => {});
}

// Koçun kendi takımı ({id, name}): bu tarayıcıda hatırlanır. Kullanıcı hesapları gelince
// (Aşama 10) tamamen sunucuya taşınacak.
export function useMyTeam() {
  const [takim, setTakim] = useState(kendiTakimim);

  function degistir(yeni) {
    try {
      yeni ? localStorage.setItem(ANAHTAR, JSON.stringify(yeni)) : localStorage.removeItem(ANAHTAR);
    } catch {
      /* depolama kapalı: sadece bu oturumda geçerli */
    }
    setTakim(yeni);
    takimiSunucuyaBildir(yeni);
  }

  return [takim, degistir];
}
