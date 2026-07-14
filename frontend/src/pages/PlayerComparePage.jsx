import { useEffect, useState } from "react";

import {
  searchCompareCandidates,
  comparePlayers,
} from "../services/unifiedPlayerCompareApi.js";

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

function formatMoney(value, currency) {
  if (value === null || value === undefined) {
    return "-";
  }

  const number = Number(value);

  if (Number.isNaN(number)) {
    return `${value} ${currency || ""}`;
  }

  return `${number.toLocaleString("tr-TR")} ${currency || ""}`;
}

function formatNumber(value) {
  if (value === null || value === undefined) {
    return "-";
  }

  const number = Number(value);

  if (Number.isNaN(number)) {
    return String(value);
  }

  return number.toLocaleString("tr-TR");
}

function CandidateCard({ player, selected, onClick }) {
  return (
    <button
      className={selected ? "compare-card selected" : "compare-card"}
      onClick={onClick}
      type="button"
    >
      <div>
        <strong>{player.player_name}</strong>
        <p>
          {player.current_team_name || "-"} • {player.primary_position || "-"} /{" "}
          {player.detailed_position || "-"}
        </p>
      </div>

      <div className="decision-badge">
        {player.scout_score ?? 0} scout
      </div>
    </button>
  );
}

function PlayerSummaryCard({ title, player }) {
  if (!player) {
    return (
      <div className="panel empty-panel">
        {title} seçilmedi.
      </div>
    );
  }

  return (
    <div className="panel player-detail-panel">
      <div className="player-header large">
        <div>
          <p className="eyebrow">{title}</p>
          <h3>{player.player_name}</h3>
          <p>
            {player.current_team_name || "-"} • {player.primary_position || "-"} /{" "}
            {player.detailed_position || "-"}
          </p>
        </div>

        <div className="decision-badge big">
          {player.scout_score ?? 0}
        </div>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Yaş</p>
          <h3>{player.age ?? "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Uyruk</p>
          <h3>{player.nationality_country || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Değer</p>
          <h3>
            {formatMoney(
              player.latest_market_value,
              player.latest_market_value_currency
            )}
          </h3>
        </div>

        <div className="mini-card">
          <p>Kaynak</p>
          <h3>{player.source_codes || "-"}</h3>
        </div>
      </div>

      <div className="player-detail-grid">
        <div className="detail-box">
          <div className="detail-box-title">
            <span>⚽</span>
            <strong>Performans</strong>
          </div>

          <div className="trait-row positive">
            <span>Maç</span>
            <strong>{formatNumber(player.total_appearances)}</strong>
          </div>

          <div className="trait-row positive">
            <span>Dakika</span>
            <strong>{formatNumber(player.total_minutes)}</strong>
          </div>

          <div className="trait-row positive">
            <span>Gol</span>
            <strong>{formatNumber(player.total_goals)}</strong>
          </div>

          <div className="trait-row positive">
            <span>Asist</span>
            <strong>{formatNumber(player.total_assists)}</strong>
          </div>
        </div>

        <div className="detail-box">
          <div className="detail-box-title">
            <span>📊</span>
            <strong>Oranlar</strong>
          </div>

          <div className="trait-row">
            <span>Gol + Asist</span>
            <strong>{formatNumber(player.goal_contributions)}</strong>
          </div>

          <div className="trait-row">
            <span>Gol / 90</span>
            <strong>{player.goals_per_90 ?? "-"}</strong>
          </div>

          <div className="trait-row">
            <span>Asist / 90</span>
            <strong>{player.assists_per_90 ?? "-"}</strong>
          </div>

          <div className="trait-row">
            <span>G+A / 90</span>
            <strong>{player.goal_contributions_per_90 ?? "-"}</strong>
          </div>
        </div>
      </div>
    </div>
  );
}

function ComparisonTable({ result }) {
  if (!result || !result.ok) {
    return (
      <div className="panel empty-panel">
        İki oyuncu seçip karşılaştırınca fark tablosu burada görünecek.
      </div>
    );
  }

  const player1 = result.player_1;
  const player2 = result.player_2;
  const comparison = result.comparison || {};

  const rows = [
    {
      label: "Yaş farkı",
      p1: player1.age ?? "-",
      p2: player2.age ?? "-",
      diff: comparison.age_difference,
    },
    {
      label: "Piyasa değeri",
      p1: formatMoney(player1.latest_market_value, player1.latest_market_value_currency),
      p2: formatMoney(player2.latest_market_value, player2.latest_market_value_currency),
      diff: formatMoney(comparison.market_value_difference, "EUR"),
    },
    {
      label: "Maç",
      p1: formatNumber(player1.total_appearances),
      p2: formatNumber(player2.total_appearances),
      diff: comparison.total_appearances_difference,
    },
    {
      label: "Dakika",
      p1: formatNumber(player1.total_minutes),
      p2: formatNumber(player2.total_minutes),
      diff: comparison.total_minutes_difference,
    },
    {
      label: "Gol",
      p1: formatNumber(player1.total_goals),
      p2: formatNumber(player2.total_goals),
      diff: comparison.total_goals_difference,
    },
    {
      label: "Asist",
      p1: formatNumber(player1.total_assists),
      p2: formatNumber(player2.total_assists),
      diff: comparison.total_assists_difference,
    },
    {
      label: "Gol + Asist",
      p1: formatNumber(player1.goal_contributions),
      p2: formatNumber(player2.goal_contributions),
      diff: comparison.goal_contributions_difference,
    },
    {
      label: "G+A / 90",
      p1: player1.goal_contributions_per_90 ?? "-",
      p2: player2.goal_contributions_per_90 ?? "-",
      diff: comparison.goal_contributions_per_90_difference,
    },
    {
      label: "Scout skoru",
      p1: player1.scout_score ?? "-",
      p2: player2.scout_score ?? "-",
      diff: comparison.scout_score_difference,
    },
  ];

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Karşılaştırma Tablosu</h3>
        <span>
          {player1.player_name} vs {player2.player_name}
        </span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Metrik</th>
            <th>{player1.player_name}</th>
            <th>{player2.player_name}</th>
            <th>Fark</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <td>
                <strong>{row.label}</strong>
              </td>
              <td>{row.p1}</td>
              <td>{row.p2}</td>
              <td>{row.diff ?? "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="note-box">
        <strong>Sistem Notları</strong>
        {(result.notes || []).map((note, index) => (
          <p key={index}>• {note}</p>
        ))}
      </div>
    </div>
  );
}

export default function PlayerComparePage() {
  const [keyword1, setKeyword1] = useState("");
  const [keyword2, setKeyword2] = useState("");
  const [candidates1, setCandidates1] = useState([]);
  const [candidates2, setCandidates2] = useState([]);
  const [selectedPlayer1, setSelectedPlayer1] = useState(null);
  const [selectedPlayer2, setSelectedPlayer2] = useState(null);
  const [comparisonResult, setComparisonResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [compareLoading, setCompareLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadInitialCandidates() {
    try {
      setError("");
      setLoading(true);

      const result = await searchCompareCandidates("", 20);

      if (!result.ok) {
        throw new Error(result.message || "Karşılaştırma adayları alınamadı.");
      }

      setCandidates1(result.data || []);
      setCandidates2(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function searchFirstPlayer() {
    try {
      setError("");
      setLoading(true);
      setComparisonResult(null);

      const result = await searchCompareCandidates(keyword1, 20);

      if (!result.ok) {
        throw new Error(result.message || "Birinci oyuncu araması başarısız.");
      }

      setCandidates1(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function searchSecondPlayer() {
    try {
      setError("");
      setLoading(true);
      setComparisonResult(null);

      const result = await searchCompareCandidates(keyword2, 20);

      if (!result.ok) {
        throw new Error(result.message || "İkinci oyuncu araması başarısız.");
      }

      setCandidates2(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runComparison() {
    try {
      setError("");

      if (!selectedPlayer1 || !selectedPlayer2) {
        throw new Error("Karşılaştırmak için iki oyuncu seçmelisin.");
      }

      if (selectedPlayer1.id === selectedPlayer2.id) {
        throw new Error("Aynı oyuncu kendisiyle karşılaştırılamaz.");
      }

      setCompareLoading(true);

      const result = await comparePlayers(selectedPlayer1.id, selectedPlayer2.id);

      if (!result.ok) {
        throw new Error(result.message || "Oyuncu karşılaştırması başarısız oldu.");
      }

      setComparisonResult(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setCompareLoading(false);
    }
  }

  useEffect(() => {
    loadInitialCandidates();
  }, []);

  return (
    <div>
      <PageTitle
        title="Oyuncu Karşılaştır"
        description="İki oyuncuyu scout skoru, piyasa değeri, performans ve kaynak bilgisine göre karşılaştır."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}

      <div className="compare-layout">
        <div className="panel">
          <div className="panel-header">
            <h3>1. Oyuncu</h3>
            <span>{selectedPlayer1?.player_name || "seçilmedi"}</span>
          </div>

          <div className="search-row">
            <input
              value={keyword1}
              onChange={(event) => setKeyword1(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  searchFirstPlayer();
                }
              }}
              placeholder="1. oyuncu ara: Eto'o, Arda..."
            />

            <button onClick={searchFirstPlayer}>Ara</button>
          </div>

          <div className="compare-card-list">
            {candidates1.map((player) => (
              <CandidateCard
                key={`p1-${player.id}`}
                player={player}
                selected={selectedPlayer1?.id === player.id}
                onClick={() => {
                  setSelectedPlayer1(player);
                  setComparisonResult(null);
                }}
              />
            ))}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3>2. Oyuncu</h3>
            <span>{selectedPlayer2?.player_name || "seçilmedi"}</span>
          </div>

          <div className="search-row">
            <input
              value={keyword2}
              onChange={(event) => setKeyword2(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  searchSecondPlayer();
                }
              }}
              placeholder="2. oyuncu ara: Kuyt, Messi..."
            />

            <button onClick={searchSecondPlayer}>Ara</button>
          </div>

          <div className="compare-card-list">
            {candidates2.map((player) => (
              <CandidateCard
                key={`p2-${player.id}`}
                player={player}
                selected={selectedPlayer2?.id === player.id}
                onClick={() => {
                  setSelectedPlayer2(player);
                  setComparisonResult(null);
                }}
              />
            ))}
          </div>
        </div>
      </div>

      <div className="button-row">
        <button onClick={runComparison}>
          {compareLoading ? "Karşılaştırılıyor..." : "Oyuncuları Karşılaştır"}
        </button>
      </div>

      <div className="compare-layout">
        <PlayerSummaryCard title="1. Oyuncu Profili" player={selectedPlayer1} />
        <PlayerSummaryCard title="2. Oyuncu Profili" player={selectedPlayer2} />
      </div>

      <ComparisonTable result={comparisonResult} />
    </div>
  );
}