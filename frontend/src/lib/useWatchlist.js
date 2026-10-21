import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../api/client";

const IDS = ["watchlist", "ids"];

// İzleme listesindeki kimlikler + ekle/çıkar. Arayüz sunucu cevabını beklemeden güncellenir;
// hata olursa eski hâline döner.
export function useWatchlist() {
  const qc = useQueryClient();
  const ids = useQuery({ queryKey: IDS, queryFn: ({ signal }) => api.watchlistIds({ signal }) });
  const set = new Set(ids.data?.ids ?? []);

  const degistir = useMutation({
    mutationFn: ({ id, ekle }) => (ekle ? api.watchlistSave(id) : api.watchlistRemove(id)),
    onMutate: async ({ id, ekle }) => {
      await qc.cancelQueries({ queryKey: IDS });
      const onceki = qc.getQueryData(IDS);
      const liste = (onceki?.ids ?? []).filter((x) => x !== id);
      qc.setQueryData(IDS, { ok: true, ids: ekle ? [...liste, id] : liste });
      return { onceki };
    },
    onError: (_hata, _degisken, baglam) => qc.setQueryData(IDS, baglam.onceki),
    onSettled: () => qc.invalidateQueries({ queryKey: ["watchlist"] }),
  });

  return {
    has: (id) => set.has(id),
    toggle: (id) => degistir.mutate({ id, ekle: !set.has(id) }),
  };
}
