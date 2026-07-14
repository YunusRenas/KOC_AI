import { useEffect, useState } from "react";

import {
  getUnifiedGlobalSummary,
  searchUnifiedGlobalPlayers,
  getTopMarketValuePlayers,
  getUnifiedGlobalPlayerProfile,
  getUnifiedGlobalSourceCoverage,
} from "../services/unifiedGlobalSearchApi.js";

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

function formatDate(value) {
  if (!value) {
    return "-";
  }

  return String(value);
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

function StatCard({ title, value }) {
  return (
    <div className="stat-card">
      <p>{title}</p>
      <h3>{value}</h3>
      <span>Unified veri havuzu</span>
    </div>
  );
}

function GlobalPlayerDetail({ profile }) {
  if (!profile || !profile.player) {
    return (
      <div className="panel empty-panel">
        Oyuncu seçildiğinde global profil burada görünecek.
      </div>
    );
  }

  const player = profile.player;
  const currentTeam = profile.current_team;
  const marketValues = profile.market_values || [];
  const transfers = profile.transfers || [];
  const sources = profile.sources || [];
  const teamHistory = profile.team_history || [];

  return (
    <div className="panel player-detail-panel">
      <div className="player-header large">
        <div>
          <p className="eyebrow">Global Oyuncu Profili</p>
          <h3>{player.player_name}</h3>
          <p>
            {player.primary_position || "Pozisyon yok"} •{" "}
            {player.nationality_country || "Uyruk yok"} •{" "}
            Veri kalitesi: {player.data_quality_level}
          </p>
        </div>

        <div className="decision-badge big">
          {currentTeam?.team_name || "Takım bilgisi yok"}
        </div>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Doğum Tarihi</p>
          <h3>{formatDate(player.date_of_birth)}</h3>
        </div>

        <div className="mini-card">
          <p>Boy</p>
          <h3>{player.height || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Ayak</p>
          <h3>{player.preferred_foot || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Kaynak Sayısı</p>
          <h3>{sources.length}</h3>
        </div>
      </div>

      <div className="player-detail-grid">
        <div className="detail-box">
          <div className="detail-box-title">
            <span>💰</span>
            <strong>Piyasa Değeri Geçmişi</strong>
          </div>

          {marketValues.length === 0 && (
            <p className="muted">Piyasa değeri bulunamadı.</p>
          )}

          {marketValues.slice(0, 10).map((item) => (
            <div className="trait-row positive" key={item.id}>
              <span>{item.market_value_date || "-"}</span>
              <strong>{formatMoney(item.market_value, item.currency)}</strong>
            </div>
          ))}
        </div>

        <div className="detail-box">
          <div className="detail-box-title">
            <span>🏟️</span>
            <strong>Takım Geçmişi</strong>
          </div>

          {teamHistory.length === 0 && (
            <p className="muted">Takım geçmişi bulunamadı.</p>
          )}

          {teamHistory.slice(0, 10).map((item) => (
            <div className="trait-row" key={item.id}>
              <span>{item.team_name || "-"}</span>
              <strong>{item.source_code || "-"}</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Transfer Kayıtları</h3>
          <span>{transfers.length} kayıt</span>
        </div>

        <table>
          <thead>
            <tr>
              <th>Tarih</th>
              <th>Eski Takım</th>
              <th>Yeni Takım</th>
              <th>Ücret</th>
              <th>Kaynak</th>
            </tr>
          </thead>

          <tbody>
            {transfers.slice(0, 10).map((item) => (
              <tr key={item.id}>
                <td>{item.transfer_date || "-"}</td>
                <td>{item.from_team_name || "-"}</td>
                <td>{item.to_team_name || "-"}</td>
                <td>{formatMoney(item.transfer_fee, item.currency)}</td>
                <td>{item.source_code || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>

        {transfers.length === 0 && (
          <p className="muted">Transfer kaydı bulunamadı.</p>
        )}
      </div>

      <div className="note-box">
        <strong>Veri Kaynakları</strong>
        {sources.length === 0 && <p>Kaynak bulunamadı.</p>}

        {sources.map((source, index) => (
          <p key={index}>
            • {source.source_code} — external id: {source.external_id}
          </p>
        ))}
      </div>
    </div>
  );
}

export default function GlobalSearchPage() {
  const [summary, setSummary] = useState(null);
  const [coverage, setCoverage] = useState(null);
  const [topPlayers, setTopPlayers] = useState([]);
  const [searchKeyword, setSearchKeyword] = useState("Arda");
  const [searchResults, setSearchResults] = useState([]);
  const [selectedProfile, setSelectedProfile] = useState(null);
  const [activeTab, setActiveTab] = useState("search");
  const [loading, setLoading] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadInitialData() {
    try {
      setError("");
      setLoading(true);

      const [summaryResult, topPlayersResult, coverageResult] = await Promise.all([
        getUnifiedGlobalSummary(),
        getTopMarketValuePlayers(20),
        getUnifiedGlobalSourceCoverage(),
      ]);

      setSummary(summaryResult);
      setTopPlayers(topPlayersResult.data || []);
      setCoverage(coverageResult);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runSearch() {
    try {
      setError("");
      setLoading(true);
      setSelectedProfile(null);

      const result = await searchUnifiedGlobalPlayers(searchKeyword, 50);

      setSearchResults(result.data || []);
      setActiveTab("search");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function openPlayerProfile(playerId) {
    try {
      setError("");
      setDetailLoading(true);

      const result = await getUnifiedGlobalPlayerProfile(playerId);

      if (!result.ok) {
        throw new Error(result.message || "Oyuncu profili alınamadı.");
      }

      setSelectedProfile(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setDetailLoading(false);
    }
  }

  useEffect(() => {
    loadInitialData();
  }, []);

  const summaryCounts = summary?.summary || {};
  const sourceCoverage = summary?.source_coverage || [];
  const qualityDistribution = summary?.quality_distribution || [];

  return (
    <div>
      <PageTitle
        title="Global Arama"
        description="Sportmonks, CSV ve Transfermarkt Kaggle verilerini tek unified havuzdan ara."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}

      <div className="stat-grid">
        <StatCard title="Oyuncu" value={summaryCounts.unified_players || 0} />
        <StatCard title="Takım" value={summaryCounts.unified_teams || 0} />
        <StatCard title="Lig" value={summaryCounts.unified_competitions || 0} />
        <StatCard title="Piyasa Değeri" value={summaryCounts.unified_player_market_values || 0} />
      </div>

      <div className="search-row">
        <input
          value={searchKeyword}
          onChange={(event) => setSearchKeyword(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              runSearch();
            }
          }}
          placeholder="Oyuncu adı yaz: Arda, Messi, Ronaldo..."
        />

        <button onClick={runSearch}>Global Ara</button>
        <button onClick={loadInitialData}>Yenile</button>
      </div>

      <div className="tabs">
        <button
          className={activeTab === "search" ? "tab active" : "tab"}
          onClick={() => setActiveTab("search")}
        >
          Arama Sonuçları
        </button>

        <button
          className={activeTab === "top" ? "tab active" : "tab"}
          onClick={() => setActiveTab("top")}
        >
          En Değerli Oyuncular
        </button>

        <button
          className={activeTab === "sources" ? "tab active" : "tab"}
          onClick={() => setActiveTab("sources")}
        >
          Kaynak Kapsamı
        </button>
      </div>

      <div className="candidate-layout">
        <div className="panel candidate-table-panel">
          {activeTab === "search" && (
            <>
              <div className="panel-header">
                <h3>Global Arama Sonuçları</h3>
                <span>{searchResults.length} oyuncu</span>
              </div>

              <table>
                <thead>
                  <tr>
                    <th>Oyuncu</th>
                    <th>Takım</th>
                    <th>Pozisyon</th>
                    <th>Uyruk</th>
                    <th>Değer</th>
                    <th>Kaynak</th>
                  </tr>
                </thead>

                <tbody>
                  {searchResults.map((player) => (
                    <tr
                      key={player.id}
                      className="candidate-row"
                      onClick={() => openPlayerProfile(player.id)}
                    >
                      <td>
                        <strong>{player.player_name}</strong>
                        <p className="table-subtitle">Kalite: {player.data_quality_level}</p>
                      </td>
                      <td>{player.current_team_name || "-"}</td>
                      <td>{player.primary_position || "-"}</td>
                      <td>{player.nationality_country || "-"}</td>
                      <td>
                        {formatMoney(
                          player.latest_market_value,
                          player.latest_market_value_currency
                        )}
                      </td>
                      <td>{player.source_codes || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {searchResults.length === 0 && (
                <p className="muted">
                  Arama yapmak için oyuncu adı yaz. Örnek: Arda, Messi, Ronaldo.
                </p>
              )}
            </>
          )}

          {activeTab === "top" && (
            <>
              <div className="panel-header">
                <h3>En Yüksek Piyasa Değerli Oyuncular</h3>
                <span>{topPlayers.length} oyuncu</span>
              </div>

              <table>
                <thead>
                  <tr>
                    <th>Oyuncu</th>
                    <th>Takım</th>
                    <th>Pozisyon</th>
                    <th>Değer</th>
                    <th>Tarih</th>
                    <th>Kaynak</th>
                  </tr>
                </thead>

                <tbody>
                  {topPlayers.map((player) => (
                    <tr
                      key={`${player.player_id}-${player.market_value_date}`}
                      className="candidate-row"
                      onClick={() => openPlayerProfile(player.player_id)}
                    >
                      <td>
                        <strong>{player.player_name}</strong>
                        <p className="table-subtitle">{player.nationality_country || "-"}</p>
                      </td>
                      <td>{player.current_team_name || "-"}</td>
                      <td>{player.primary_position || "-"}</td>
                      <td>{formatMoney(player.market_value, player.currency)}</td>
                      <td>{player.market_value_date || "-"}</td>
                      <td>{player.source_code || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {activeTab === "sources" && (
            <>
              <div className="panel-header">
                <h3>Veri Kaynağı Kapsamı</h3>
                <span>{sourceCoverage.length} mapping satırı</span>
              </div>

              <table>
                <thead>
                  <tr>
                    <th>Kaynak</th>
                    <th>Kaynak Tipi</th>
                    <th>Entity</th>
                    <th>Kayıt</th>
                  </tr>
                </thead>

                <tbody>
                  {sourceCoverage.map((item, index) => (
                    <tr key={index}>
                      <td>
                        <strong>{item.source_code}</strong>
                        <p className="table-subtitle">{item.source_name}</p>
                      </td>
                      <td>{item.source_type}</td>
                      <td>{item.entity_type}</td>
                      <td>{item.mapping_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="note-box">
                <strong>Veri Kalitesi Dağılımı</strong>
                {qualityDistribution.map((item) => (
                  <p key={item.data_quality_level}>
                    • Seviye {item.data_quality_level}: {item.player_count} oyuncu
                  </p>
                ))}
              </div>

              {coverage && (
                <div className="note-box">
                  <strong>Import Log Özeti</strong>
                  {(coverage.import_logs || []).slice(0, 5).map((log, index) => (
                    <p key={index}>
                      • {log.source_code} / {log.import_type} / {log.status} / found:{" "}
                      {log.records_found}
                    </p>
                  ))}
                </div>
              )}
            </>
          )}
        </div>

        {detailLoading ? (
          <LoadingBox />
        ) : (
          <GlobalPlayerDetail profile={selectedProfile} />
        )}
      </div>
    </div>
  );
}