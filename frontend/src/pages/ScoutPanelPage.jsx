import { useEffect, useState } from "react";

import {
  getScoutOptions,
  searchScoutPlayers,
  getYoungTalents,
  getValueOpportunities,
  getPositionShortlist,
} from "../services/unifiedScoutApi.js";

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

function valueToInput(value) {
  if (value === null || value === undefined) {
    return "";
  }

  return value;
}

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
      <h3>{value}</h3>
      <span>{subtitle}</span>
    </div>
  );
}

function ScoutScoreBadge({ score }) {
  const finalScore = score ?? 0;

  return <span className="decision-badge">{finalScore} scout</span>;
}

function PlayerTable({ title, players, onSelectPlayer }) {
  return (
    <div className="panel candidate-table-panel">
      <div className="panel-header">
        <h3>{title}</h3>
        <span>{players.length} oyuncu</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Oyuncu</th>
            <th>Takım</th>
            <th>Yaş</th>
            <th>Pozisyon</th>
            <th>Uyruk</th>
            <th>Değer</th>
            <th>Performans</th>
            <th>Skor</th>
          </tr>
        </thead>

        <tbody>
          {players.map((player) => (
            <tr
              key={`${player.id}-${player.player_name}`}
              className="candidate-row"
              onClick={() => onSelectPlayer(player)}
            >
              <td>
                <strong>{player.player_name}</strong>
                <p className="table-subtitle">
                  Kaynak: {player.source_codes || "-"}
                </p>
              </td>

              <td>{player.current_team_name || "-"}</td>
              <td>{player.age || "-"}</td>
              <td>
                {player.primary_position || "-"}
                <p className="table-subtitle">{player.detailed_position || "-"}</p>
              </td>
              <td>{player.nationality_country || "-"}</td>
              <td>
                {formatMoney(
                  player.latest_market_value,
                  player.latest_market_value_currency
                )}
              </td>
              <td>
                <strong>
                  {player.total_goals || 0}G / {player.total_assists || 0}A
                </strong>
                <p className="table-subtitle">
                  {player.total_minutes || 0} dk • G+A/90:{" "}
                  {player.goal_contributions_per_90 ?? "-"}
                </p>
              </td>
              <td>
                <ScoutScoreBadge score={player.scout_score} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {players.length === 0 && (
        <p className="muted">Bu filtrelere uygun oyuncu bulunamadı.</p>
      )}
    </div>
  );
}

function PlayerSideDetail({ player }) {
  if (!player) {
    return (
      <div className="panel empty-panel">
        Oyuncuya tıklayınca scout detayları burada görünecek.
      </div>
    );
  }

  return (
    <div className="panel player-detail-panel">
      <div className="player-header large">
        <div>
          <p className="eyebrow">Scout Detayı</p>
          <h3>{player.player_name}</h3>
          <p>
            {player.primary_position || "-"} / {player.detailed_position || "-"} •{" "}
            {player.nationality_country || "-"}
          </p>
        </div>

        <ScoutScoreBadge score={player.scout_score} />
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Yaş</p>
          <h3>{player.age || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Takım</p>
          <h3>{player.current_team_name || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Piyasa Değeri</p>
          <h3>
            {formatMoney(
              player.latest_market_value,
              player.latest_market_value_currency
            )}
          </h3>
        </div>

        <div className="mini-card">
          <p>Veri Kalitesi</p>
          <h3>{player.data_quality_level || "-"}</h3>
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
            <strong>{player.total_appearances || 0}</strong>
          </div>

          <div className="trait-row positive">
            <span>Dakika</span>
            <strong>{player.total_minutes || 0}</strong>
          </div>

          <div className="trait-row positive">
            <span>Gol</span>
            <strong>{player.total_goals || 0}</strong>
          </div>

          <div className="trait-row positive">
            <span>Asist</span>
            <strong>{player.total_assists || 0}</strong>
          </div>

          <div className="trait-row positive">
            <span>Gol + Asist</span>
            <strong>{player.goal_contributions || 0}</strong>
          </div>
        </div>

        <div className="detail-box">
          <div className="detail-box-title">
            <span>📊</span>
            <strong>90 Dakika Oranları</strong>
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

          <div className="trait-row">
            <span>Sarı Kart</span>
            <strong>{player.total_yellow_cards || 0}</strong>
          </div>

          <div className="trait-row">
            <span>Kırmızı Kart</span>
            <strong>{player.total_red_cards || 0}</strong>
          </div>
        </div>
      </div>

      <div className="note-box">
        <strong>Yorum</strong>
        <p>
          Bu skor şu an yaş, piyasa değeri, veri kalitesi, takım bilgisi ve
          performans istatistiklerine göre hesaplanıyor. İleride lig seviyesi,
          pozisyona özel metrikler ve AI yorumu da eklenecek.
        </p>
      </div>
    </div>
  );
}

export default function ScoutPanelPage() {
  const [options, setOptions] = useState(null);
  const [players, setPlayers] = useState([]);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  const [activeMode, setActiveMode] = useState("custom");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [filters, setFilters] = useState({
    keyword: "",
    position: "",
    nationality: "",
    team: "",
    preferredFoot: "",
    minAge: "",
    maxAge: "",
    minMarketValue: "",
    maxMarketValue: "",
    minQuality: 2,
    limit: 50,
  });

  async function loadOptions() {
    try {
      setError("");
      const result = await getScoutOptions();
      setOptions(result);
    } catch (err) {
      setError(err.message);
    }
  }

  function updateFilter(key, value) {
    setFilters((current) => ({
      ...current,
      [key]: value,
    }));
  }

  async function runCustomSearch() {
    try {
      setError("");
      setLoading(true);
      setActiveMode("custom");
      setSelectedPlayer(null);

      const result = await searchScoutPlayers(filters);

      if (!result.ok) {
        throw new Error(result.message || "Scout araması başarısız oldu.");
      }

      setPlayers(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runYoungTalents() {
    try {
      setError("");
      setLoading(true);
      setActiveMode("young");
      setSelectedPlayer(null);

      const result = await getYoungTalents({
        maxAge: filters.maxAge || 23,
        maxMarketValue: filters.maxMarketValue || 10000000,
        minQuality: filters.minQuality || 2,
        limit: filters.limit || 50,
      });

      if (!result.ok) {
        throw new Error(result.message || "Genç yetenek araması başarısız oldu.");
      }

      setPlayers(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runValueOpportunities() {
    try {
      setError("");
      setLoading(true);
      setActiveMode("value");
      setSelectedPlayer(null);

      const result = await getValueOpportunities({
        minAge: filters.minAge || 18,
        maxAge: filters.maxAge || 27,
        maxMarketValue: filters.maxMarketValue || 5000000,
        minQuality: filters.minQuality || 2,
        limit: filters.limit || 50,
      });

      if (!result.ok) {
        throw new Error(result.message || "Fırsat oyuncusu araması başarısız oldu.");
      }

      setPlayers(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runPositionShortlist() {
    try {
      setError("");
      setLoading(true);
      setActiveMode("position");
      setSelectedPlayer(null);

      const result = await getPositionShortlist({
        position: filters.position || "Attack",
        maxAge: filters.maxAge || 26,
        maxMarketValue: filters.maxMarketValue,
        minQuality: filters.minQuality || 2,
        limit: filters.limit || 50,
      });

      if (!result.ok) {
        throw new Error(result.message || "Pozisyon shortlist araması başarısız oldu.");
      }

      setPlayers(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOptions();
  }, []);

  const positions = options?.positions || [];
  const nationalities = options?.nationalities || [];
  const teams = options?.teams || [];
  const feet = options?.feet || [];

  const tableTitle =
    activeMode === "young"
      ? "Genç Yetenek Adayları"
      : activeMode === "value"
        ? "Fırsat Oyuncuları"
        : activeMode === "position"
          ? "Pozisyon Shortlist"
          : "Özel Scout Araması";

  return (
    <div>
      <PageTitle
        title="Scout Paneli"
        description="Oyuncuları yaş, pozisyon, ülke, piyasa değeri ve performans destekli scout skoruna göre filtrele."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}

      <div className="stat-grid">
        <StatCard
          title="Pozisyon"
          value={positions.length}
          subtitle="filtre seçeneği"
        />

        <StatCard
          title="Ülke"
          value={nationalities.length}
          subtitle="uyruk seçeneği"
        />

        <StatCard
          title="Takım"
          value={teams.length}
          subtitle="takım seçeneği"
        />

        <StatCard
          title="Ayak"
          value={feet.length}
          subtitle="ayak seçeneği"
        />
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Scout Filtreleri</h3>
          <span>Performans destekli arama</span>
        </div>

        <div className="form-grid">
          <label>
            Oyuncu adı
            <input
              value={filters.keyword}
              onChange={(event) => updateFilter("keyword", event.target.value)}
              placeholder="Arda, Messi, Ronaldo..."
            />
          </label>

          <label>
            Pozisyon
            <input
              value={filters.position}
              onChange={(event) => updateFilter("position", event.target.value)}
              placeholder="Attack, Midfield, Defender..."
              list="scout-position-options"
            />
            <datalist id="scout-position-options">
              {positions.map((item) => (
                <option key={item.position} value={item.position} />
              ))}
            </datalist>
          </label>

          <label>
            Uyruk
            <input
              value={filters.nationality}
              onChange={(event) => updateFilter("nationality", event.target.value)}
              placeholder="Turkey, Germany..."
              list="scout-nationality-options"
            />
            <datalist id="scout-nationality-options">
              {nationalities.map((item) => (
                <option key={item.country_name} value={item.country_name} />
              ))}
            </datalist>
          </label>

          <label>
            Takım
            <input
              value={filters.team}
              onChange={(event) => updateFilter("team", event.target.value)}
              placeholder="Celtic, Besiktas..."
              list="scout-team-options"
            />
            <datalist id="scout-team-options">
              {teams.map((item) => (
                <option key={item.team_name} value={item.team_name} />
              ))}
            </datalist>
          </label>

          <label>
            Ayak
            <input
              value={filters.preferredFoot}
              onChange={(event) => updateFilter("preferredFoot", event.target.value)}
              placeholder="left, right, both"
              list="scout-foot-options"
            />
            <datalist id="scout-foot-options">
              {feet.map((item) => (
                <option key={item.preferred_foot} value={item.preferred_foot} />
              ))}
            </datalist>
          </label>

          <label>
            Minimum yaş
            <input
              type="number"
              value={valueToInput(filters.minAge)}
              onChange={(event) => updateFilter("minAge", event.target.value)}
              placeholder="18"
            />
          </label>

          <label>
            Maksimum yaş
            <input
              type="number"
              value={valueToInput(filters.maxAge)}
              onChange={(event) => updateFilter("maxAge", event.target.value)}
              placeholder="23"
            />
          </label>

          <label>
            Maksimum piyasa değeri
            <input
              type="number"
              value={valueToInput(filters.maxMarketValue)}
              onChange={(event) => updateFilter("maxMarketValue", event.target.value)}
              placeholder="10000000"
            />
          </label>

          <label>
            Minimum veri kalitesi
            <input
              type="number"
              value={filters.minQuality}
              onChange={(event) => updateFilter("minQuality", event.target.value)}
              min="1"
              max="5"
            />
          </label>

          <label>
            Limit
            <input
              type="number"
              value={filters.limit}
              onChange={(event) => updateFilter("limit", event.target.value)}
              min="1"
              max="500"
            />
          </label>
        </div>

        <div className="button-row">
          <button onClick={runCustomSearch}>Özel Scout Ara</button>
          <button onClick={runYoungTalents}>Genç Yetenekler</button>
          <button onClick={runValueOpportunities}>Fırsat Oyuncuları</button>
          <button onClick={runPositionShortlist}>Pozisyon Shortlist</button>
        </div>
      </div>

      <div className="candidate-layout">
        <PlayerTable
          title={tableTitle}
          players={players}
          onSelectPlayer={setSelectedPlayer}
        />

        <PlayerSideDetail player={selectedPlayer} />
      </div>
    </div>
  );
}