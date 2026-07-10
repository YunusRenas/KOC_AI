import {
  getSportmonksCacheSummary,
  getSportmonksLeagues,
  getSportmonksTeams,
  getSportmonksPlayerSummary,
  getSportmonksPlayers,
  getSportmonksSquads,
  searchSportmonksPlayers,
} from "./services/sportmonksCacheApi.js";

async function runTest() {
  console.log("Sportmonks frontend API test başlıyor...");

  const cacheSummary = await getSportmonksCacheSummary();
  console.log("1) Cache summary:", cacheSummary);

  const leagues = await getSportmonksLeagues(5);
  console.log("2) Leagues:", leagues);

  const teams = await getSportmonksTeams(5);
  console.log("3) Teams:", teams);

  const playerSummary = await getSportmonksPlayerSummary();
  console.log("4) Player summary:", playerSummary);

  const players = await getSportmonksPlayers(5);
  console.log("5) Players:", players);

  const playerSearch = await searchSportmonksPlayers("a", 5);
  console.log("6) Player search:", playerSearch);

  const squads = await getSportmonksSquads(5);
  console.log("7) Squads:", squads);

  console.log("Sportmonks frontend API test tamamlandı.");
}

runTest().catch((error) => {
  console.error("Sportmonks frontend API test hatası:");
  console.error(error);
});