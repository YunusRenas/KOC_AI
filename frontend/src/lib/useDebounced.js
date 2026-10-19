import { useEffect, useState } from "react";

export function useDebounced(deger, ms = 300) {
  const [gecikmeli, setGecikmeli] = useState(deger);

  useEffect(() => {
    const zamanlayici = setTimeout(() => setGecikmeli(deger), ms);
    return () => clearTimeout(zamanlayici);
  }, [deger, ms]);

  return gecikmeli;
}
