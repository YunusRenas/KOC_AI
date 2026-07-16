import { useEffect, useState } from "react";

import {
  searchPlayersForReport,
  getPlayerScoutReport,
} from "../services/unifiedPlayerReportApi.js";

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

  return <div className="error-box">HATA: {message}</div>;
}

function LoadingBox({ message = "Yükleniyor..." }) {
  return <div className="panel">{message}</div>;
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

function formatMoney(value, currency = "EUR") {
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

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "-";
  }

  return date.toLocaleDateString("tr-TR");
}

function StatCard({ title, value, subtitle }) {
  return (
    <div className="stat-card">
      <p>{title}</p>
      <h3>{value ?? "-"}</h3>
      <span>{subtitle}</span>
    </div>
  );
}

function CandidateCard({ player, selected, onClick }) {
  return (
    <button
      type="button"
      className={selected ? "report-candidate-card selected" : "report-candidate-card"}
      onClick={onClick}
    >
      <div>
        <strong>{player.player_name}</strong>

        <p>
          {player.current_team_name || "-"} • {player.primary_position || "-"} /{" "}
          {player.detailed_position || "-"}
        </p>

        <span>
          G+A: {formatNumber(player.goal_contributions)} • G+A/90:{" "}
          {player.goal_contributions_per_90 ?? "-"}
        </span>

        <span>
          Kaynak: {player.source_codes || "-"} •{" "}
          {player.has_performance_data ? "Performans var" : "Performans yok"}
        </span>
      </div>

      <div className="decision-badge">
        {player.scout_score ?? 0}
      </div>
    </button>
  );
}

function DataQualityWarningPanel({ report }) {
  if (!report) {
    return null;
  }

  const profile = report.profile || {};
  const performance = report.performance_summary || {};
  const seasonStats = report.season_stats || [];
  const marketValues = report.market_values || [];
  const transfers = report.transfers || [];
  const sources = report.sources || [];

  const sourceCodes = String(profile.source_codes || "");
  const hasTransfermarkt = sourceCodes.toUpperCase().includes("TRANSFERMARKT");
  const hasSampleSource = sourceCodes.toUpperCase().includes("SAMPLE");
  const hasPerformance =
    Number(performance.total_minutes || 0) > 0 ||
    Number(performance.total_appearances || 0) > 0 ||
    seasonStats.length > 0;

  const hasMarketValue = marketValues.length > 0 || profile.latest_market_value;
  const hasTransferHistory = transfers.length > 0;
  const hasMultipleSources = sources.length > 1;

  let status = "Sınırlı veri";
  let statusClass = "warning";
  let explanation =
    "Bu oyuncu için bazı veri alanları eksik. Rapor kullanılabilir ama karar verirken dikkatli olunmalı.";

  if (hasTransfermarkt && hasPerformance && hasMarketValue) {
    status = "Güçlü veri";
    statusClass = "good";
    explanation =
      "Bu oyuncuda kaynak, performans ve piyasa değeri bilgisi mevcut. Rapor daha güvenilir okunabilir.";
  } else if (hasPerformance || hasTransfermarkt) {
    status = "Orta seviye veri";
    statusClass = "medium";
    explanation =
      "Bu oyuncuda bazı güçlü veri sinyalleri var ama rapor tam kapsamlı değil.";
  }

  const checks = [
    {
      label: "Transfermarkt kaynağı",
      ok: hasTransfermarkt,
      detail: hasTransfermarkt ? "Var" : "Yok",
    },
    {
      label: "Sample veri",
      ok: !hasSampleSource,
      detail: hasSampleSource ? "Sample oyuncu olabilir" : "Sample baskın değil",
    },
    {
      label: "Performans verisi",
      ok: hasPerformance,
      detail: hasPerformance ? "Var" : "Yok",
    },
    {
      label: "Sezon istatistiği",
      ok: seasonStats.length > 0,
      detail: `${seasonStats.length} kayıt`,
    },
    {
      label: "Piyasa değeri",
      ok: Boolean(hasMarketValue),
      detail: hasMarketValue ? "Var" : "Yok",
    },
    {
      label: "Transfer geçmişi",
      ok: hasTransferHistory,
      detail: hasTransferHistory ? `${transfers.length} kayıt` : "Yok",
    },
    {
      label: "Çoklu kaynak",
      ok: hasMultipleSources,
      detail: hasMultipleSources ? `${sources.length} kaynak` : `${sources.length} kaynak`,
    },
  ];

  return (
    <div className={`panel report-quality-panel ${statusClass}`}>
      <div className="panel-header">
        <h3>Veri Kalitesi Uyarısı</h3>
        <span>{status}</span>
      </div>

      <p className="quality-explanation">{explanation}</p>

      <div className="quality-check-grid">
        {checks.map((item) => (
          <div
            key={item.label}
            className={item.ok ? "quality-check good" : "quality-check bad"}
          >
            <span>{item.ok ? "✅" : "⚠️"}</span>
            <div>
              <strong>{item.label}</strong>
              <p>{item.detail}</p>
            </div>
          </div>
        ))}
      </div>

      {hasSampleSource && !hasPerformance && (
        <div className="note-box">
          <strong>Yorum</strong>
          <p>
            Bu oyuncu şu anda sample veri kaynağından geliyor ve performans
            istatistiği bağlı görünmüyor. Daha güçlü rapor için Transfermarkt
            verisi olan veya performans verisi bulunan oyuncuları seç.
          </p>
        </div>
      )}
    </div>
  );
}

function DecisionPanel({ decision }) {
  if (!decision) {
    return null;
  }

  return (
    <div className="panel decision-panel">
      <div className="panel-header">
        <h3>Sistem Kararı</h3>
        <span>KOÇ AI değerlendirmesi</span>
      </div>

      <div className="decision-result">
        <h2>{decision.decision || "-"}</h2>
        <p>{decision.recommendation || "-"}</p>
      </div>
    </div>
  );
}

function ProfilePanel({ profile }) {
  if (!profile) {
    return (
      <div className="panel empty-panel">
        Oyuncu seçince profil burada görünecek.
      </div>
    );
  }

  return (
    <div className="panel player-detail-panel">
      <div className="player-header large">
        <div>
          <p className="eyebrow">Oyuncu Scout Raporu</p>
          <h3>{profile.player_name}</h3>
          <p>
            {profile.current_team_name || "-"} • {profile.primary_position || "-"} /{" "}
            {profile.detailed_position || "-"}
          </p>
        </div>

        <div className="decision-badge big">
          {profile.scout_score ?? 0}
        </div>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Yaş</p>
          <h3>{profile.age ?? "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Uyruk</p>
          <h3>{profile.nationality_country || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Ayak</p>
          <h3>{profile.preferred_foot || "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Boy</p>
          <h3>{profile.height ? `${profile.height} cm` : "-"}</h3>
        </div>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Piyasa Değeri</p>
          <h3>
            {formatMoney(
              profile.latest_market_value,
              profile.latest_market_value_currency
            )}
          </h3>
        </div>

        <div className="mini-card">
          <p>Değer Tarihi</p>
          <h3>{formatDate(profile.latest_market_value_date)}</h3>
        </div>

        <div className="mini-card">
          <p>Veri Kalitesi</p>
          <h3>{profile.data_quality_level ?? "-"}</h3>
        </div>

        <div className="mini-card">
          <p>Kaynak</p>
          <h3>{profile.source_codes || "-"}</h3>
        </div>
      </div>
    </div>
  );
}

function PerformanceSummaryPanel({ performance }) {
  if (!performance) {
    return null;
  }

  return (
    <div className="stat-grid">
      <StatCard
        title="Toplam Maç"
        value={formatNumber(performance.total_appearances)}
        subtitle="veri toplamı"
      />

      <StatCard
        title="Toplam Dakika"
        value={formatNumber(performance.total_minutes)}
        subtitle="oynanmış dakika"
      />

      <StatCard
        title="Toplam Gol"
        value={formatNumber(performance.total_goals)}
        subtitle="performans verisi"
      />

      <StatCard
        title="Toplam Asist"
        value={formatNumber(performance.total_assists)}
        subtitle="performans verisi"
      />

      <StatCard
        title="Gol + Asist"
        value={formatNumber(performance.goal_contributions)}
        subtitle="skor katkısı"
      />

      <StatCard
        title="Gol / 90"
        value={performance.goals_per_90 ?? "-"}
        subtitle="90 dakika başına"
      />

      <StatCard
        title="Asist / 90"
        value={performance.assists_per_90 ?? "-"}
        subtitle="90 dakika başına"
      />

      <StatCard
        title="G+A / 90"
        value={performance.goal_contributions_per_90 ?? "-"}
        subtitle="90 dakika başına"
      />
    </div>
  );
}

function NotesPanel({ title, items, icon }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>
          {icon} {title}
        </h3>
        <span>{items.length} not</span>
      </div>

      <div className="report-note-list">
        {items.map((item, index) => (
          <p key={index}>• {item}</p>
        ))}
      </div>

      {items.length === 0 && (
        <p className="muted">Not bulunamadı.</p>
      )}
    </div>
  );
}

function SeasonStatsTable({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Sezon İstatistikleri</h3>
        <span>{rows.length} kayıt</span>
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
            <th>G+A/90</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item, index) => (
            <tr key={`${item.id}-${index}`}>
              <td>{item.season || "-"}</td>
              <td>{item.team_name || "-"}</td>
              <td>{item.competition_name || "-"}</td>
              <td>{formatNumber(item.appearances)}</td>
              <td>{formatNumber(item.minutes_played)}</td>
              <td>{formatNumber(item.goals)}</td>
              <td>{formatNumber(item.assists)}</td>
              <td>{item.goal_contributions_per_90 ?? "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && (
        <p className="muted">Sezon istatistiği bulunamadı.</p>
      )}
    </div>
  );
}

function MarketValuesTable({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Piyasa Değeri Geçmişi</h3>
        <span>{rows.length} kayıt</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Tarih</th>
            <th>Değer</th>
            <th>Para Birimi</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item) => (
            <tr key={item.id}>
              <td>{formatDate(item.market_value_date)}</td>
              <td>{formatNumber(item.market_value)}</td>
              <td>{item.currency || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && (
        <p className="muted">Piyasa değeri geçmişi bulunamadı.</p>
      )}
    </div>
  );
}

function TransferHistoryTable({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Transfer Geçmişi</h3>
        <span>{rows.length} kayıt</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Tarih</th>
            <th>Sezon</th>
            <th>Nereden</th>
            <th>Nereye</th>
            <th>Ücret</th>
            <th>Tip</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item) => (
            <tr key={item.id}>
              <td>{formatDate(item.transfer_date)}</td>
              <td>{item.transfer_season || "-"}</td>
              <td>{item.from_team_name || "-"}</td>
              <td>{item.to_team_name || "-"}</td>
              <td>{formatMoney(item.transfer_fee, item.currency)}</td>
              <td>{item.transfer_type || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && (
        <p className="muted">Transfer geçmişi bulunamadı.</p>
      )}
    </div>
  );
}

function SourcesTable({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Kaynak Bilgileri</h3>
        <span>{rows.length} kaynak</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Kaynak Kodu</th>
            <th>Kaynak Adı</th>
            <th>External ID</th>
            <th>Tarih</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item, index) => (
            <tr key={`${item.source_code}-${item.external_id}-${index}`}>
              <td>{item.source_code || "-"}</td>
              <td>{item.source_name || "-"}</td>
              <td>{item.external_id || "-"}</td>
              <td>{formatDate(item.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && (
        <p className="muted">Kaynak bilgisi bulunamadı.</p>
      )}
    </div>
  );
}

export default function PlayerReportPage() {
  const [keyword, setKeyword] = useState("");
  const [players, setPlayers] = useState([]);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  const [report, setReport] = useState(null);
  const [loadingSearch, setLoadingSearch] = useState(false);
  const [loadingReport, setLoadingReport] = useState(false);
  const [error, setError] = useState("");
  const [filterMode, setFilterMode] = useState("all");

  async function loadInitialPlayers() {
    try {
      setError("");
      setLoadingSearch(true);

      const result = await searchPlayersForReport("", 30);

      if (!result.ok) {
        throw new Error(result.message || "Rapor oyuncuları alınamadı.");
      }

      setPlayers(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSearch(false);
    }
  }

  async function searchPlayers() {
    try {
      setError("");
      setLoadingSearch(true);
      setReport(null);
      setSelectedPlayer(null);

      const result = await searchPlayersForReport(keyword, 50);

      if (!result.ok) {
        throw new Error(result.message || "Oyuncu araması başarısız oldu.");
      }

      setPlayers(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSearch(false);
    }
  }

  async function openReport(player) {
    try {
      setError("");
      setLoadingReport(true);
      setSelectedPlayer(player);

      const result = await getPlayerScoutReport(player.id);

      if (!result.ok) {
        throw new Error(result.message || "Oyuncu raporu alınamadı.");
      }

      setReport(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingReport(false);
    }
  }

  useEffect(() => {
    loadInitialPlayers();
  }, []);

  const visiblePlayers = players.filter((player) => {
    if (filterMode === "performance") {
      return player.has_performance_data;
    }

    if (filterMode === "transfermarkt") {
      return player.has_transfermarkt_source;
    }

    return true;
  });

  const profile = report?.profile || null;
  const performanceSummary = report?.performance_summary || null;
  const decision = report?.decision || null;
  const strengths = report?.strengths || [];
  const risks = report?.risks || [];
  const seasonStats = report?.season_stats || [];
  const marketValues = report?.market_values || [];
  const transfers = report?.transfers || [];
  const sources = report?.sources || [];

  return (
    <div>
      <PageTitle
        title="Oyuncu Scout Raporu"
        description="Tek bir oyuncu için profil, performans, piyasa değeri, transfer geçmişi ve sistem kararını incele."
      />

      {error && <ErrorBox message={error} />}

      <div className="report-layout">
        <div className="panel report-search-panel">
          <div className="panel-header">
            <h3>Oyuncu Ara</h3>
            <span>{visiblePlayers.length} aday</span>
          </div>

          <div className="search-row">
            <input
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  searchPlayers();
                }
              }}
              placeholder="Oyuncu ara: Eto, Arda, Messi..."
            />

            <button onClick={searchPlayers}>
              {loadingSearch ? "Aranıyor..." : "Ara"}
            </button>
          </div>

          <div className="report-filter-row">
            <button
              type="button"
              className={filterMode === "all" ? "filter-pill active" : "filter-pill"}
              onClick={() => setFilterMode("all")}
            >
              Tümü
            </button>

            <button
              type="button"
              className={filterMode === "performance" ? "filter-pill active" : "filter-pill"}
              onClick={() => setFilterMode("performance")}
            >
              Performans Verisi Olanlar
            </button>

            <button
              type="button"
              className={filterMode === "transfermarkt" ? "filter-pill active" : "filter-pill"}
              onClick={() => setFilterMode("transfermarkt")}
            >
              Transfermarkt
            </button>
          </div>

          <div className="report-candidate-list">
            {visiblePlayers.map((player) => (
              <CandidateCard
                key={player.id}
                player={player}
                selected={selectedPlayer?.id === player.id}
                onClick={() => openReport(player)}
              />
            ))}
          </div>

          {visiblePlayers.length === 0 && (
            <p className="muted">
              Bu filtreye uygun oyuncu bulunamadı. Aramayı temizleyip tekrar dene.
            </p>
          )}
        </div>

        <div className="report-main">
          {loadingReport && (
            <LoadingBox message="Oyuncu scout raporu hazırlanıyor..." />
          )}

          {!report && !loadingReport && (
            <div className="panel empty-panel">
              Soldan bir oyuncu seç. Oyuncu scout raporu burada görünecek.
            </div>
          )}

          {report && (
            <>
              <ProfilePanel profile={profile} />

              <DataQualityWarningPanel report={report} />

              <DecisionPanel decision={decision} />

              <PerformanceSummaryPanel performance={performanceSummary} />

              <div className="report-section-grid">
                <NotesPanel
                  title="Güçlü Yönler"
                  icon="✅"
                  items={strengths}
                />

                <NotesPanel
                  title="Riskler"
                  icon="⚠️"
                  items={risks}
                />
              </div>

              <SeasonStatsTable rows={seasonStats} />

              <div className="report-section-grid">
                <MarketValuesTable rows={marketValues} />
                <TransferHistoryTable rows={transfers} />
              </div>

              <SourcesTable rows={sources} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}