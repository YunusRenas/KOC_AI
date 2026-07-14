import { useEffect, useState } from "react";

import {
  getAppearancesSummary,
  getTopGoalPlayers,
  getTopAssistPlayers,
  getTopMinutesPlayers,
  getPlayerSeasonStats,
  importAppearances,
} from "../services/unifiedAppearancesApi.js";

function PageTitle({ title, description }) {
  return (
    <div className="page-title">
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  );
}

function ErrorBox({ message }) {
  if (!message) return null;

  return <div className="error-box">{message}</div>;
}

function LoadingBox() {
  return <div className="panel">Yükleniyor...</div>;
}

function StatCard({ title, value, subtitle }) {
  return (
    <div className="stat-card">
      <p>{title}</p>
      <h3>{value ?? 0}</h3>
      <span>{subtitle}</span>
    </div>
  );
}

function formatNumber(value) {
  if (value === null || value === undefined) {
    return "0";
  }

  const number = Number(value);

  if (Number.isNaN(number)) {
    return String(value);
  }

  return number.toLocaleString("tr-TR");
}

function PlayerPerformanceTable({ title, players, onSelectPlayer }) {
  return (
    <div className="panel candidate-table-panel">
      <div className="panel-header">
        <h3>{title}</h3>
        <span>{players.length} kayıt</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Oyuncu</th>
            <th>Takım</th>
            <th>Lig</th>
            <th>Sezon</th>
            <th>Maç</th>
            <th>Dakika</th>
            <th>Gol</th>
            <th>Asist</th>
          </tr>
        </thead>

        <tbody>
          {players.map((player, index) => (
            <tr
              key={`${player.player_id}-${player.season}-${index}`}
              className="candidate-row"
              onClick={() => onSelectPlayer(player)}
            >
              <td>
                <strong>{player.player_name}</strong>
                <p className="table-subtitle">ID: {player.player_id}</p>
              </td>
              <td>{player.team_name || "-"}</td>
              <td>{player.competition_name || "-"}</td>
              <td>{player.season || "-"}</td>
              <td>{formatNumber(player.appearances)}</td>
              <td>{formatNumber(player.minutes_played)}</td>
              <td>{formatNumber(player.goals)}</td>
              <td>{formatNumber(player.assists)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {players.length === 0 && (
        <p className="muted">Bu listede gösterilecek performans kaydı yok.</p>
      )}
    </div>
  );
}

function PlayerSeasonDetail({ player, seasonStats }) {
  if (!player) {
    return (
      <div className="panel empty-panel">
        Oyuncuya tıklayınca sezon performans detayları burada görünecek.
      </div>
    );
  }

  const totalAppearances = seasonStats.reduce(
    (total, item) => total + Number(item.appearances || 0),
    0
  );

  const totalMinutes = seasonStats.reduce(
    (total, item) => total + Number(item.minutes_played || 0),
    0
  );

  const totalGoals = seasonStats.reduce(
    (total, item) => total + Number(item.goals || 0),
    0
  );

  const totalAssists = seasonStats.reduce(
    (total, item) => total + Number(item.assists || 0),
    0
  );

  return (
    <div className="panel player-detail-panel">
      <div className="player-header large">
        <div>
          <p className="eyebrow">Sezon Performans Detayı</p>
          <h3>{player.player_name}</h3>
          <p>
            {player.team_name || "-"} • {player.competition_name || "-"} •{" "}
            {player.season || "-"}
          </p>
        </div>

        <div className="decision-badge big">
          {formatNumber(totalGoals)}G / {formatNumber(totalAssists)}A
        </div>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Toplam Maç</p>
          <h3>{formatNumber(totalAppearances)}</h3>
        </div>

        <div className="mini-card">
          <p>Toplam Dakika</p>
          <h3>{formatNumber(totalMinutes)}</h3>
        </div>

        <div className="mini-card">
          <p>Toplam Gol</p>
          <h3>{formatNumber(totalGoals)}</h3>
        </div>

        <div className="mini-card">
          <p>Toplam Asist</p>
          <h3>{formatNumber(totalAssists)}</h3>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Sezon Kayıtları</h3>
          <span>{seasonStats.length} satır</span>
        </div>

        <table>
          <thead>
            <tr>
              <th>Sezon</th>
              <th>Takım</th>
              <th>Lig</th>
              <th>Maç</th>
              <th>Dakika</th>
              <th>Gol</th>
              <th>Asist</th>
              <th>Kart</th>
            </tr>
          </thead>

          <tbody>
            {seasonStats.map((item, index) => (
              <tr key={`${item.player_id}-${item.season}-${index}`}>
                <td>{item.season || "-"}</td>
                <td>{item.team_name || "-"}</td>
                <td>{item.competition_name || "-"}</td>
                <td>{formatNumber(item.appearances)}</td>
                <td>{formatNumber(item.minutes_played)}</td>
                <td>{formatNumber(item.goals)}</td>
                <td>{formatNumber(item.assists)}</td>
                <td>
                  {formatNumber(item.yellow_cards)} / {formatNumber(item.red_cards)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {seasonStats.length === 0 && (
          <p className="muted">Bu oyuncu için sezon istatistiği bulunamadı.</p>
        )}
      </div>
    </div>
  );
}

export default function PerformanceStatsPage() {
  const [summary, setSummary] = useState(null);
  const [topGoals, setTopGoals] = useState([]);
  const [topAssists, setTopAssists] = useState([]);
  const [topMinutes, setTopMinutes] = useState([]);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  const [selectedPlayerStats, setSelectedPlayerStats] = useState([]);
  const [activeTab, setActiveTab] = useState("goals");
  const [seasonFilter, setSeasonFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadPerformanceData() {
    try {
      setError("");
      setLoading(true);

      const [summaryResult, goalsResult, assistsResult, minutesResult] =
        await Promise.all([
          getAppearancesSummary(),
          getTopGoalPlayers(30, seasonFilter),
          getTopAssistPlayers(30, seasonFilter),
          getTopMinutesPlayers(30, seasonFilter),
        ]);

      setSummary(summaryResult);
      setTopGoals(goalsResult.data || []);
      setTopAssists(assistsResult.data || []);
      setTopMinutes(minutesResult.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runPilotImport() {
    try {
      setError("");
      setLoading(true);

      const result = await importAppearances(5000);

      if (!result.ok) {
        throw new Error(result.result?.message || result.message || "Import başarısız oldu.");
      }

      await loadPerformanceData();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function openPlayerStats(player) {
    try {
      setError("");
      setDetailLoading(true);
      setSelectedPlayer(player);

      const result = await getPlayerSeasonStats(player.player_id, 30);

      if (!result.ok) {
        throw new Error(result.message || "Oyuncu sezon istatistikleri alınamadı.");
      }

      setSelectedPlayerStats(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setDetailLoading(false);
    }
  }

  useEffect(() => {
    loadPerformanceData();
  }, []);

  const summaryData = summary?.summary || {};
  const seasonDistribution = summary?.season_distribution || [];

  const activePlayers =
    activeTab === "goals"
      ? topGoals
      : activeTab === "assists"
        ? topAssists
        : topMinutes;

  const activeTitle =
    activeTab === "goals"
      ? "En Çok Gol Atan Oyuncular"
      : activeTab === "assists"
        ? "En Çok Asist Yapan Oyuncular"
        : "En Çok Dakika Alan Oyuncular";

  return (
    <div>
      <PageTitle
        title="Performans İstatistikleri"
        description="Transfermarkt appearances verilerinden gol, asist, dakika ve sezon performanslarını incele."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}

      <div className="stat-grid">
        <StatCard
          title="Performans Satırı"
          value={formatNumber(summaryData.stat_rows)}
          subtitle="sezon istatistiği"
        />

        <StatCard
          title="Oyuncu"
          value={formatNumber(summaryData.player_count)}
          subtitle="performans verisi olan"
        />

        <StatCard
          title="Toplam Gol"
          value={formatNumber(summaryData.total_goals)}
          subtitle="appearances verisi"
        />

        <StatCard
          title="Toplam Asist"
          value={formatNumber(summaryData.total_assists)}
          subtitle="appearances verisi"
        />
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Performans Kontrol</h3>
          <span>Transfermarkt Kaggle</span>
        </div>

        <div className="search-row">
          <input
            value={seasonFilter}
            onChange={(event) => setSeasonFilter(event.target.value)}
            placeholder="Sezon filtresi: 2012, 2023..."
          />

          <button onClick={loadPerformanceData}>Verileri Yenile</button>
          <button onClick={runPilotImport}>5000 Satır Pilot Import</button>
        </div>

        <div className="note-box">
          <strong>Sezon dağılımı</strong>
          {seasonDistribution.slice(0, 8).map((item) => (
            <p key={item.season}>
              • {item.season || "Unknown"}: {item.player_count} oyuncu,{" "}
              {formatNumber(item.total_goals)} gol,{" "}
              {formatNumber(item.total_assists)} asist
            </p>
          ))}

          {seasonDistribution.length === 0 && (
            <p>Henüz sezon dağılımı bulunamadı.</p>
          )}
        </div>
      </div>

      <div className="tabs">
        <button
          className={activeTab === "goals" ? "tab active" : "tab"}
          onClick={() => setActiveTab("goals")}
        >
          Gol Krallığı
        </button>

        <button
          className={activeTab === "assists" ? "tab active" : "tab"}
          onClick={() => setActiveTab("assists")}
        >
          Asist Krallığı
        </button>

        <button
          className={activeTab === "minutes" ? "tab active" : "tab"}
          onClick={() => setActiveTab("minutes")}
        >
          Dakika Liderleri
        </button>
      </div>

      <div className="candidate-layout">
        <PlayerPerformanceTable
          title={activeTitle}
          players={activePlayers}
          onSelectPlayer={openPlayerStats}
        />

        {detailLoading ? (
          <LoadingBox />
        ) : (
          <PlayerSeasonDetail
            player={selectedPlayer}
            seasonStats={selectedPlayerStats}
          />
        )}
      </div>
    </div>
  );
}