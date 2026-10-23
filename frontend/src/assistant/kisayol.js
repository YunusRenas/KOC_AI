// Esc paneli yalnız odak paneldeyken (ya da hiçbir yerde değilken) kapatır; sayfadaki bir kutu Esc'yi
// kendi işi için kullanıyorsa (izleme notunu iptal etmek gibi) panel açık kalır. Saf: Node ile test edilir.
export function escPaneliKapatsin(olay, aktif, panel, govde) {
  if (olay.defaultPrevented) return false;
  return !aktif || aktif === govde || Boolean(panel?.contains(aktif));
}
