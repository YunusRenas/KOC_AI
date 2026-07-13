import {
  getUnifiedGlobalHealth,
  getUnifiedGlobalSummary,
  searchUnifiedGlobalPlayers,
  getTopMarketValuePlayers,
  getUnifiedGlobalSourceCoverage,
  getUnifiedGlobalPlayerProfile,
} from "./services/unifiedGlobalSearchApi.js";

async function runTest() {
  console.log("Unified Global Search frontend API test başlıyor...");

  const health = await getUnifiedGlobalHealth();
  console.log("1) Health:", health);

  const summary = await getUnifiedGlobalSummary();
  console.log("2) Summary:", summary);

  const ardaSearch = await searchUnifiedGlobalPlayers("Arda", 10);
  console.log("3) Arda search:", ardaSearch);

  const topPlayers = await getTopMarketValuePlayers(10);
  console.log("4) Top market value players:", topPlayers);

  const coverage = await getUnifiedGlobalSourceCoverage();
  console.log("5) Source coverage:", coverage);

  const firstPlayer = ardaSearch?.data?.[0] || topPlayers?.data?.[0];

  if (firstPlayer) {
    const playerId = firstPlayer.id || firstPlayer.player_id;
    const profile = await getUnifiedGlobalPlayerProfile(playerId);
    console.log("6) First player profile:", profile);
  } else {
    console.log("6) Oyuncu bulunamadı, profile testi atlandı.");
  }

  console.log("Unified Global Search frontend API test tamamlandı.");
}

runTest().catch((error) => {
  console.error("Unified Global Search frontend API test hatası:");
  console.error(error);
});