import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

import { api } from "../api/client";
import { useOturum } from "../auth/Oturum";

// Eski sürüm takımı tarayıcıda (hesaptan bağımsız) tutuyordu; bir kez temizlenir
try {
  localStorage.removeItem("koc-takimim");
} catch {
  /* depolama kapalı olabilir */
}

// Koçun kendi takımı ({id, name} | null): hesapta tutulur, /auth/me ile gelir (sunucu tek kaynak).
// Değiştirince sunucuya yazılır ve hesap yeniden okunur; brifing kadrosu da tazelenir.
export function useMyTeam() {
  const { kullanici, yenile } = useOturum();
  const onbellek = useQueryClient();
  const takim = kullanici?.my_club ?? null;

  const degistir = useCallback(async (yeni) => {
    try {
      await api.briefingMyClub(yeni?.id ?? null);
    } catch {
      /* yazılamadıysa sunucudaki takım geçerli kalır; aşağıdaki okuma onu gösterir */
    }
    await yenile();
    onbellek.invalidateQueries({ queryKey: ["briefing"] });
    onbellek.invalidateQueries({ queryKey: ["briefing-unread"] });
  }, [yenile, onbellek]);

  return [takim, degistir];
}
