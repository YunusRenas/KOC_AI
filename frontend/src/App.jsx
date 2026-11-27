import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  Legend
} from "recharts";
import "./App.css";

import {
  getSportmonksCacheSummary,
  getSportmonksLeagues,
  getSportmonksTeams,
  searchSportmonksTeams,
  getSportmonksSyncLogs,
  syncSportmonksCache,
  getSportmonksPlayerSummary,
  getSportmonksPlayers,
  searchSportmonksPlayers,
  getSportmonksSquads,
  getSportmonksTeamSquad,
  syncSportmonksPlayersAndSquads
} from "./services/sportmonksCacheApi.js";
import GlobalSearchPage from "./pages/GlobalSearchPage.jsx";
import ScoutPanelPage from "./pages/ScoutPanelPage.jsx";
import PerformanceStatsPage from "./pages/PerformanceStatsPage.jsx";
import PlayerComparePage from "./pages/PlayerComparePage.jsx";
import DataQualityPage from "./pages/DataQualityPage.jsx";
import DataExpansionPage from "./pages/DataExpansionPage.jsx";
import PlayerReportPage from "./pages/PlayerReportPage.jsx";
import TeamFitPage from "./pages/TeamFitPage.jsx";

const API_BASE_URL = "";

function buildUrl(path, params = {}) {
  const url = new URL(API_BASE_URL + path, window.location.origin);

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.append(key, value);
    }
  });

  return url.toString();
}

async function apiGet(path, params = {}) {
  const response = await fetch(buildUrl(path, params));
  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || "API hatası oluştu.");
  }

  return data;
}

async function apiPost(path, body = {}) {
  const response = await fetch(API_BASE_URL + path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(body)
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || "API hatası oluştu.");
  }

  return data;
}

function formatScore(value) {
  const number = Number(value || 0);
  return `%${number.toFixed(1)}`;
}

function scoreClass(value, reverse = false) {
  const number = Number(value || 0);

  if (reverse) {
    if (number >= 75) return "score-red";
    if (number >= 55) return "score-orange";
    if (number >= 35) return "score-yellow";
    return "score-green";
  }

  if (number >= 80) return "score-green";
  if (number >= 65) return "score-blue";
  if (number >= 50) return "score-yellow";
  if (number >= 35) return "score-orange";
  return "score-red";
}

function normalizeChartValue(value) {
  const number = Number(value || 0);

  if (Number.isNaN(number)) return 0;
  if (number < 0) return 0;
  if (number > 100) return 100;

  return Number(number.toFixed(1));
}

function formatMetricName(key) {
  return String(key || "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatDateTime(value) {
  if (!value) return "Tarih yok";

  try {
    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return String(value);
    }

    return date.toLocaleString("tr-TR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit"
    });
  } catch {
    return String(value);
  }
}

function healthLabel(key) {
  const labels = {
    players: "Oyuncu Sayısı",
    player_stats: "İstatistik Kaydı",
    final_player_reports: "Final Rapor",
    scout_decision_assessments: "Scout Kararı",
    ai_coach_chat_logs: "AI Koç Sohbet Kaydı"
  };

  return labels[key] || key;
}

const menuItems = [
  { id: "dashboard", label: "Dashboard", icon: "🏠" },
  { id: "search", label: "Oyuncu Ara", icon: "🔍" },
  { id: "compare", label: "Oyuncu Karşılaştır", icon: "📊" },
  { id: "shortlist", label: "Transfer Adayları", icon: "⭐" },
  { id: "coach", label: "AI Koç", icon: "🤖" },
  { id: "live-data", label: "Canlı Veri", icon: "🌐" },
  { id: "global-search", label: "Global Arama", icon: "🌍" },
  { id: "scout-panel", label: "Scout Paneli", icon: "🕵️" },
  { id: "performance-stats", label: "Performans", icon: "📊" },
  { id: "player-compare", label: "Oyuncu Karşılaştır", icon: "⚖️" },
  { id: "data-quality", label: "Veri Kalitesi", icon: "🧹" },
  { id: "data-expansion", label: "Veri Genişletme", icon: "📦" },
  { id: "player-report", label: "Scout Raporu", icon: "📋" },
  { id: "team-fit", label: "Takım Uyumu", icon: "🧩" },
  { id: "reports", label: "Rapor Geçmişi", icon: "📁" },
  { id: "system", label: "Sistem Sağlığı", icon: "🛡️" }
];

const defaultCoachExamples = [
  "Salah alınır mı?",
  "Haaland'ın riski ne?",
  "Final skoru neden düşük?",
  "En iyi transfer adaylarını göster.",
  "Riskli adayları göster.",
  "Veri eksiği olan oyuncular kim?",
  "Forvet oyuncusu öner.",
  "Kanat oyuncusu öner."
];

function Sidebar({ activePage, setActivePage }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-logo">⚽</div>
        <div>
          <h1>KOÇ AI</h1>
          <p>Football Intelligence</p>
        </div>
      </div>

      <div className="menu">
        {menuItems.map((item) => (
          <button
            key={item.id}
            className={activePage === item.id ? "menu-item active" : "menu-item"}
            onClick={() => setActivePage(item.id)}
          >
            <span>{item.icon}</span>
            {item.label}
          </button>
        ))}
      </div>

      <div className="system-card">
        <span className="online-dot"></span>
        <div>
          <strong>Sistem Durumu</strong>
          <p>Frontend aktif</p>
        </div>
      </div>
    </aside>
  );
}

function Topbar() {
  return (
    <header className="topbar">
      <div>
        <h2>KOÇ AI Football Intelligence</h2>
        <p>Modern futbolcu analiz ve scout karar platformu</p>
      </div>

      <div className="topbar-actions">
        <select defaultValue="2024/2025">
          <option>2024/2025</option>
        </select>

        <select defaultValue="EPL">
          <option>EPL</option>
          <option>Tümü</option>
        </select>
      </div>
    </header>
  );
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
      <span>Genel sistem verisi</span>
    </div>
  );
}

function DashboardQuickActions({ onNavigate }) {
  return (
    <div className="panel dashboard-actions-panel">
      <div className="panel-header">
        <h3>Hızlı Aksiyonlar</h3>
        <span>Tek tıkla geçiş</span>
      </div>

      <div className="quick-action-grid">
        <button className="quick-action-card" onClick={() => onNavigate("search")}>
          <span>🔍</span>
          <strong>Oyuncu Ara</strong>
          <p>Oyuncu bul ve final kartını aç.</p>
        </button>

        <button className="quick-action-card" onClick={() => onNavigate("compare")}>
          <span>📊</span>
          <strong>Karşılaştır</strong>
          <p>İki oyuncuyu grafiklerle kıyasla.</p>
        </button>

        <button className="quick-action-card" onClick={() => onNavigate("shortlist")}>
          <span>⭐</span>
          <strong>Adaylar</strong>
          <p>Transfer adaylarını listele.</p>
        </button>

        <button className="quick-action-card" onClick={() => onNavigate("coach")}>
          <span>🤖</span>
          <strong>AI Koç</strong>
          <p>Doğal dille soru sor.</p>
        </button>

        <button className="quick-action-card" onClick={() => onNavigate("live-data")}>
          <span>🌐</span>
          <strong>Canlı Veri</strong>
          <p>Sportmonks cache verisini görüntüle.</p>
        </button>
      </div>
    </div>
  );
}

function DashboardPage({ onNavigate, onComparePlayer }) {
  const [summary, setSummary] = useState(null);
  const [selectedCard, setSelectedCard] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const data = await apiGet("/api/v1/dashboard/summary");
        setSummary(data);
      } catch (err) {
        setError(err.message);
      }
    }

    load();
  }, []);

  async function openLatestReport(item) {
    try {
      setError("");
      setDetailLoading(true);

      const data = await apiGet("/api/v1/player/card", {
        name: item.player_name,
        season: item.season || "2024/2025",
        competition: item.competition || "EPL",
        save: false
      });

      setSelectedCard(data.card);
    } catch (err) {
      setError(err.message);
    } finally {
      setDetailLoading(false);
    }
  }

  if (error) return <ErrorBox message={error} />;
  if (!summary) return <LoadingBox />;

  return (
    <div>
      <PageTitle
        title="Dashboard"
        description="Genel özet, hızlı aksiyonlar ve son analiz detayları."
      />

      <div className="stat-grid">
        {(summary.summary_cards || []).map((card) => (
          <StatCard key={card.title} title={card.title} value={card.value} />
        ))}
      </div>

      <div className="dashboard-layout">
        <div className="dashboard-left">
          <DashboardQuickActions onNavigate={onNavigate} />

          <div className="panel">
            <div className="panel-header">
              <h3>Son Analizler</h3>
              <span>Detay için tıkla</span>
            </div>

            <div className="list">
              {(summary.latest_reports || []).length === 0 && (
                <p className="muted">Henüz kayıtlı analiz yok.</p>
              )}

              {(summary.latest_reports || []).map((item, index) => (
                <button
                  key={index}
                  className="dashboard-report-row"
                  onClick={() => openLatestReport(item)}
                >
                  <div>
                    <strong>{item.player_name}</strong>
                    <p>{item.position_group} • {item.priority_level}</p>
                  </div>

                  <div className={scoreClass(item.final_scout_score)}>
                    {formatScore(item.final_scout_score)}
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="dashboard-right">
          {detailLoading ? (
            <LoadingBox />
          ) : selectedCard ? (
            <PlayerCard card={selectedCard} onComparePlayer={onComparePlayer} />
          ) : (
            <div className="panel dashboard-info-panel">
              <h3>Detay Paneli</h3>
              <p>
                Son analizlerden bir oyuncuya tıklayınca burada detay kartı açılır.
                Dashboard sade kalır, detaylar ayrı panelde görünür.
              </p>

              <div className="dashboard-info-list">
                <span>✅ Final scout skoru</span>
                <span>✅ Risk özeti</span>
                <span>✅ Güçlü / zayıf yönler</span>
                <span>✅ AI Koç tavsiyesi</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function PlayerScoreCards({ card }) {
  const scoreCards = card?.score_cards || [];
  const riskCards = card?.risk_cards || [];

  return (
    <div className="mini-grid">
      {scoreCards.map((item) => (
        <div className="mini-card" key={item.title}>
          <p>{item.title}</p>
          <h3 className={scoreClass(item.value)}>{formatScore(item.value)}</h3>
        </div>
      ))}

      {riskCards.map((item) => (
        <div className="mini-card" key={item.title}>
          <p>{item.title}</p>
          <h3 className={scoreClass(item.value, true)}>{formatScore(item.value)}</h3>
        </div>
      ))}
    </div>
  );
}

function getPlayerDetailScores(card) {
  return card?.detail_engine?.scores || {};
}

function getStrengthWeaknessList(card) {
  const scores = getPlayerDetailScores(card);

  const items = Object.entries(scores).map(([key, value]) => ({
    name: formatMetricName(key),
    value: normalizeChartValue(value)
  }));

  return {
    strengths: [...items].sort((a, b) => b.value - a.value).slice(0, 3),
    weaknesses: [...items].sort((a, b) => a.value - b.value).slice(0, 3)
  };
}

function DetailScoreList({ card }) {
  const scores = getPlayerDetailScores(card);
  const entries = Object.entries(scores);

  if (entries.length === 0) {
    return (
      <div className="detail-score-empty">
        Pozisyona özel alt skor bulunamadı.
      </div>
    );
  }

  return (
    <div className="detail-score-list">
      {entries.map(([key, value]) => {
        const score = normalizeChartValue(value);

        return (
          <div className="detail-score-row" key={key}>
            <div className="detail-score-top">
              <span>{formatMetricName(key)}</span>
              <strong className={scoreClass(score)}>{formatScore(score)}</strong>
            </div>

            <div className="detail-score-bar">
              <div
                className="detail-score-fill"
                style={{ width: `${score}%` }}
              ></div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function PlayerCard({ card, onComparePlayer }) {
  if (!card || !card.player) {
    return (
      <div className="panel empty-panel">
        Oyuncu seçildiğinde final kart burada görünecek.
      </div>
    );
  }

  const strengthsWeaknesses = getStrengthWeaknessList(card);
  const scores = card.scores || {};
  const detailEngine = card.detail_engine || {};

  return (
    <div className="panel player-detail-panel">
      <div className="player-header large">
        <div>
          <p className="eyebrow">Oyuncu Final Profili</p>
          <h3>{card.player.name}</h3>
          <p>
            {card.player.position_group} • {card.player.season} •{" "}
            {card.player.competition}
          </p>
        </div>

        <button
          type="button"
          className="decision-badge big compare-button"
          onClick={() => onComparePlayer && onComparePlayer(card.player.name)}
        >
          Alternatiflerle karşılaştır
        </button>
      </div>

      <PlayerScoreCards card={card} />

      <div className="player-detail-grid">
        <div className="detail-box">
          <div className="detail-box-title">
            <span>⚽</span>
            <strong>Pozisyona Özel Alt Skorlar</strong>
          </div>

          <p className="detail-description">
            Motor tipi: {detailEngine.type || "Bilinmiyor"} • Ana skor:{" "}
            <strong className={scoreClass(detailEngine.main_score)}>
              {formatScore(detailEngine.main_score)}
            </strong>
          </p>

          <DetailScoreList card={card} />
        </div>

        <div className="detail-box">
          <div className="detail-box-title">
            <span>✅</span>
            <strong>Güçlü Yönler</strong>
          </div>

          {strengthsWeaknesses.strengths.length === 0 && (
            <p className="muted">Güçlü yön verisi yok.</p>
          )}

          {strengthsWeaknesses.strengths.map((item) => (
            <div className="trait-row positive" key={item.name}>
              <span>{item.name}</span>
              <strong>{formatScore(item.value)}</strong>
            </div>
          ))}

          <div className="detail-box-title second">
            <span>⚠️</span>
            <strong>Geliştirilecek / Zayıf Alanlar</strong>
          </div>

          {strengthsWeaknesses.weaknesses.length === 0 && (
            <p className="muted">Zayıf alan verisi yok.</p>
          )}

          {strengthsWeaknesses.weaknesses.map((item) => (
            <div className="trait-row warning" key={item.name}>
              <span>{item.name}</span>
              <strong>{formatScore(item.value)}</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="risk-summary-grid">
        <div className="risk-summary-card">
          <p>Toplam Risk</p>
          <h3 className={scoreClass(scores.total_risk_score, true)}>
            {formatScore(scores.total_risk_score)}
          </h3>
        </div>

        <div className="risk-summary-card">
          <p>Sakatlık Riski</p>
          <h3 className={scoreClass(scores.injury_risk_score, true)}>
            {formatScore(scores.injury_risk_score)}
          </h3>
        </div>

        <div className="risk-summary-card">
          <p>Finansal Risk</p>
          <h3 className={scoreClass(scores.financial_risk_score, true)}>
            {formatScore(scores.financial_risk_score)}
          </h3>
        </div>

        <div className="risk-summary-card">
          <p>Veri Güveni</p>
          <h3 className={scoreClass(scores.data_confidence_score)}>
            {formatScore(scores.data_confidence_score)}
          </h3>
        </div>
      </div>

      <div className="ai-note">
        <strong>KOÇ AI Tavsiyesi</strong>
        <p>{card.decision?.recommendation || "Tavsiye bulunamadı."}</p>
      </div>

      {card.missing_data_notes?.length > 0 && (
        <div className="note-box">
          <strong>Eksik Veri Notları</strong>
          {card.missing_data_notes.slice(0, 6).map((note, index) => (
            <p key={index}>• {note}</p>
          ))}
        </div>
      )}
    </div>
  );
}

function PlayerSearchPage({ onComparePlayer }) {
  const [query, setQuery] = useState("Salah");
  const [players, setPlayers] = useState([]);
  const [selectedCard, setSelectedCard] = useState(null);
  const [error, setError] = useState("");

  async function searchPlayers() {
    try {
      setError("");
      const data = await apiGet("/api/v1/players/search", {
        query,
        limit: 10
      });

      setPlayers(data.players || []);
    } catch (err) {
      setError(err.message);
    }
  }

  async function openPlayer(name) {
    try {
      setError("");
      const data = await apiGet("/api/v1/player/card", {
        name,
        season: "2024/2025",
        competition: "EPL",
        save: true
      });

      setSelectedCard(data.card);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <PageTitle
        title="Oyuncu Ara"
        description="Oyuncu arat, seç ve final scout kartını görüntüle."
      />

      <div className="search-row">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Oyuncu adı yaz..."
        />
        <button onClick={searchPlayers}>Ara</button>
      </div>

      {error && <ErrorBox message={error} />}

      <div className="two-column">
        <div className="panel">
          <div className="panel-header">
            <h3>Arama Sonuçları</h3>
            <span>{players.length} oyuncu</span>
          </div>

          <div className="list">
            {players.map((player) => (
              <button
                key={player.id}
                className="player-button"
                onClick={() => openPlayer(player.name)}
              >
                {player.name}
              </button>
            ))}

            {players.length === 0 && (
              <p className="muted">Arama yapmak için oyuncu adı yaz.</p>
            )}
          </div>
        </div>

        <PlayerCard card={selectedCard} onComparePlayer={onComparePlayer} />
      </div>
    </div>
  );
}

function CompareBar({ title, leftName, rightName, leftValue, rightValue, reverse = false }) {
  const left = Number(leftValue || 0);
  const right = Number(rightValue || 0);

  return (
    <div className="compare-row">
      <h4>{title}</h4>

      <div className="compare-line">
        <div className="compare-label">
          <span>{leftName}</span>
          <strong className={scoreClass(left, reverse)}>{formatScore(left)}</strong>
        </div>
        <div className="bar">
          <div className="bar-fill left" style={{ width: `${Math.min(left, 100)}%` }}></div>
        </div>
      </div>

      <div className="compare-line">
        <div className="compare-label">
          <span>{rightName}</span>
          <strong className={scoreClass(right, reverse)}>{formatScore(right)}</strong>
        </div>
        <div className="bar">
          <div className="bar-fill right" style={{ width: `${Math.min(right, 100)}%` }}></div>
        </div>
      </div>
    </div>
  );
}

function buildMainComparisonData(leftCard, rightCard) {
  const leftScores = leftCard?.scores || {};
  const rightScores = rightCard?.scores || {};

  return [
    {
      name: "Final",
      [leftCard.player.name]: normalizeChartValue(leftScores.final_scout_score),
      [rightCard.player.name]: normalizeChartValue(rightScores.final_scout_score)
    },
    {
      name: "Rol",
      [leftCard.player.name]: normalizeChartValue(leftScores.role_score),
      [rightCard.player.name]: normalizeChartValue(rightScores.role_score)
    },
    {
      name: "Veri",
      [leftCard.player.name]: normalizeChartValue(leftScores.data_confidence_score),
      [rightCard.player.name]: normalizeChartValue(rightScores.data_confidence_score)
    },
    {
      name: "Değer",
      [leftCard.player.name]: normalizeChartValue(leftScores.value_score),
      [rightCard.player.name]: normalizeChartValue(rightScores.value_score)
    },
    {
      name: "Düşük Risk",
      [leftCard.player.name]: normalizeChartValue(100 - Number(leftScores.total_risk_score || 0)),
      [rightCard.player.name]: normalizeChartValue(100 - Number(rightScores.total_risk_score || 0))
    }
  ];
}

function buildRadarData(leftCard, rightCard) {
  const leftDetail = getPlayerDetailScores(leftCard);
  const rightDetail = getPlayerDetailScores(rightCard);

  const keys = Array.from(
    new Set([
      ...Object.keys(leftDetail),
      ...Object.keys(rightDetail)
    ])
  );

  if (keys.length === 0) {
    return buildMainComparisonData(leftCard, rightCard).map((item) => ({
      metric: item.name,
      [leftCard.player.name]: item[leftCard.player.name],
      [rightCard.player.name]: item[rightCard.player.name]
    }));
  }

  return keys.slice(0, 8).map((key) => ({
    metric: key.replaceAll("_", " "),
    [leftCard.player.name]: normalizeChartValue(leftDetail[key]),
    [rightCard.player.name]: normalizeChartValue(rightDetail[key])
  }));
}

function ComparisonCharts({ leftCard, rightCard }) {
  const mainData = buildMainComparisonData(leftCard, rightCard);
  const radarData = buildRadarData(leftCard, rightCard);

  return (
    <div className="chart-grid">
      <div className="chart-card">
        <div className="panel-header">
          <h3>Genel Skor Karşılaştırması</h3>
          <span>Final / Rol / Veri / Risk</span>
        </div>

        <div className="chart-box">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={mainData}>
              <XAxis dataKey="name" stroke="#9fbfaf" />
              <YAxis stroke="#9fbfaf" domain={[0, 100]} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0b1f16",
                  border: "1px solid #1d4d35",
                  borderRadius: "10px",
                  color: "#eefdf4"
                }}
              />
              <Legend />
              <Bar dataKey={leftCard.player.name} fill="#22c55e" radius={[6, 6, 0, 0]} />
              <Bar dataKey={rightCard.player.name} fill="#84cc16" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="chart-card">
        <div className="panel-header">
          <h3>Pozisyona Özel Radar</h3>
          <span>Alt skor kıyaslaması</span>
        </div>

        <div className="chart-box">
          <ResponsiveContainer width="100%" height={300}>
            <RadarChart data={radarData}>
              <PolarGrid stroke="#1d4d35" />
              <PolarAngleAxis dataKey="metric" stroke="#9fbfaf" />
              <PolarRadiusAxis stroke="#9fbfaf" domain={[0, 100]} />
              <Radar
                name={leftCard.player.name}
                dataKey={leftCard.player.name}
                stroke="#22c55e"
                fill="#22c55e"
                fillOpacity={0.28}
              />
              <Radar
                name={rightCard.player.name}
                dataKey={rightCard.player.name}
                stroke="#84cc16"
                fill="#84cc16"
                fillOpacity={0.2}
              />
              <Legend />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0b1f16",
                  border: "1px solid #1d4d35",
                  borderRadius: "10px",
                  color: "#eefdf4"
                }}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

function ComparisonPage({ initialLeftName }) {
  const [leftName, setLeftName] = useState(initialLeftName || "Mohamed Salah");
  const [rightName, setRightName] = useState("Erling Haaland");
  const [leftCard, setLeftCard] = useState(null);
  const [rightCard, setRightCard] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (initialLeftName) {
      setLeftName(initialLeftName);
    }
  }, [initialLeftName]);

  async function compare() {
    try {
      setError("");

      const left = await apiGet("/api/v1/player/card", {
        name: leftName,
        season: "2024/2025",
        competition: "EPL",
        save: true
      });

      const right = await apiGet("/api/v1/player/card", {
        name: rightName,
        season: "2024/2025",
        competition: "EPL",
        save: true
      });

      setLeftCard(left.card);
      setRightCard(right.card);
    } catch (err) {
      setError(err.message);
    }
  }

  const leftScores = leftCard?.scores || {};
  const rightScores = rightCard?.scores || {};

  return (
    <div>
      <PageTitle
        title="Oyuncu Karşılaştır"
        description="İki oyuncuyu final skor, rol skoru, risk ve veri güveni açısından kıyasla."
      />

      <div className="search-row">
        <input value={leftName} onChange={(e) => setLeftName(e.target.value)} />
        <input value={rightName} onChange={(e) => setRightName(e.target.value)} />
        <button onClick={compare}>Karşılaştır</button>
      </div>

      {error && <ErrorBox message={error} />}

      {leftCard && rightCard && (
        <div className="panel">
          <div className="compare-header">
            <div>
              <h3>{leftCard.player.name}</h3>
              <p>{leftCard.player.position_group}</p>
            </div>

            <span className="vs">VS</span>

            <div>
              <h3>{rightCard.player.name}</h3>
              <p>{rightCard.player.position_group}</p>
            </div>
          </div>

          <ComparisonCharts leftCard={leftCard} rightCard={rightCard} />

          <CompareBar
            title="Final Scout Skoru"
            leftName={leftCard.player.name}
            rightName={rightCard.player.name}
            leftValue={leftScores.final_scout_score}
            rightValue={rightScores.final_scout_score}
          />

          <CompareBar
            title="Rol Skoru"
            leftName={leftCard.player.name}
            rightName={rightCard.player.name}
            leftValue={leftScores.role_score}
            rightValue={rightScores.role_score}
          />

          <CompareBar
            title="Veri Güveni"
            leftName={leftCard.player.name}
            rightName={rightCard.player.name}
            leftValue={leftScores.data_confidence_score}
            rightValue={rightScores.data_confidence_score}
          />

          <CompareBar
            title="Toplam Risk"
            leftName={leftCard.player.name}
            rightName={rightCard.player.name}
            leftValue={leftScores.total_risk_score}
            rightValue={rightScores.total_risk_score}
            reverse
          />
        </div>
      )}
    </div>
  );
}

function TransferCandidatesPage({ onComparePlayer }) {
  const [mode, setMode] = useState("top");
  const [items, setItems] = useState([]);
  const [selectedCard, setSelectedCard] = useState(null);
  const [error, setError] = useState("");

  async function load(selectedMode) {
    try {
      setError("");
      setMode(selectedMode);
      setSelectedCard(null);

      let path = "/api/v1/dashboard/top-candidates";
      let key = "candidates";

      if (selectedMode === "risky") {
        path = "/api/v1/dashboard/risky-candidates";
        key = "players";
      }

      if (selectedMode === "missing") {
        path = "/api/v1/dashboard/missing-data";
        key = "players";
      }

      const data = await apiGet(path, {
        season: "2024/2025",
        competition: "EPL",
        limit: 20
      });

      setItems(data[key] || []);
    } catch (err) {
      setError(err.message);
    }
  }

  async function openCandidate(playerName) {
    try {
      setError("");

      const data = await apiGet("/api/v1/player/card", {
        name: playerName,
        season: "2024/2025",
        competition: "EPL",
        save: true
      });

      setSelectedCard(data.card);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load("top");
  }, []);

  return (
    <div>
      <PageTitle
        title="Transfer Adayları"
        description="Adayları listele, skorlarını grafikle karşılaştır ve seçilen oyuncunun detay kartını aç."
      />

      <div className="tabs">
        <button className={mode === "top" ? "tab active" : "tab"} onClick={() => load("top")}>
          En İyi Adaylar
        </button>
        <button className={mode === "risky" ? "tab active" : "tab"} onClick={() => load("risky")}>
          Riskli Adaylar
        </button>
        <button className={mode === "missing" ? "tab active" : "tab"} onClick={() => load("missing")}>
          Veri Eksiği
        </button>
      </div>

      {error && <ErrorBox message={error} />}

      {items.length > 0 && (
        <div className="panel">
          <div className="panel-header">
            <h3>Aday Skor Karşılaştırması</h3>
            <span>Listedeki oyuncular</span>
          </div>

          <div className="chart-box">
            <ResponsiveContainer width="100%" height={320}>
              <BarChart
                data={items.slice(0, 10).map((item) => ({
                  name: item.player_name,
                  final: normalizeChartValue(item.final_scout_score),
                  risk: normalizeChartValue(item.total_risk_score),
                  veri: normalizeChartValue(item.data_confidence_score)
                }))}
              >
                <XAxis dataKey="name" stroke="#9fbfaf" />
                <YAxis stroke="#9fbfaf" domain={[0, 100]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0b1f16",
                    border: "1px solid #1d4d35",
                    borderRadius: "10px",
                    color: "#eefdf4"
                  }}
                />
                <Legend />
                <Bar dataKey="final" name="Final Skor" fill="#22c55e" radius={[6, 6, 0, 0]} />
                <Bar dataKey="risk" name="Risk" fill="#f97316" radius={[6, 6, 0, 0]} />
                <Bar dataKey="veri" name="Veri Güveni" fill="#84cc16" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="candidate-layout">
        <div className="panel candidate-table-panel">
          <div className="panel-header">
            <h3>Aday Listesi</h3>
            <span>{items.length} oyuncu</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Oyuncu</th>
                <th>Pozisyon</th>
                <th>Final</th>
                <th>Risk</th>
                <th>Veri</th>
                <th>Karar</th>
              </tr>
            </thead>

            <tbody>
              {items.map((item, index) => (
                <tr
                  key={index}
                  className={
                    selectedCard?.player?.name === item.player_name
                      ? "candidate-row active"
                      : "candidate-row"
                  }
                  onClick={() => openCandidate(item.player_name)}
                >
                  <td>
                    <strong>{item.player_name}</strong>
                    <p className="table-subtitle">{item.priority_level}</p>
                  </td>
                  <td>{item.position_group}</td>
                  <td className={scoreClass(item.final_scout_score)}>
                    {formatScore(item.final_scout_score)}
                  </td>
                  <td className={scoreClass(item.total_risk_score, true)}>
                    {formatScore(item.total_risk_score)}
                  </td>
                  <td>{formatScore(item.data_confidence_score)}</td>
                  <td>{item.decision_label}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {items.length === 0 && (
            <p className="muted">
              Henüz kayıt yok. Oyuncu Ara ekranından birkaç oyuncuyu aç.
            </p>
          )}
        </div>

        <PlayerCard card={selectedCard} onComparePlayer={onComparePlayer} />
      </div>
    </div>
  );
}

function LiveDataPage() {
  const [cacheSummary, setCacheSummary] = useState(null);
  const [playerSummary, setPlayerSummary] = useState(null);
  const [leagues, setLeagues] = useState([]);
  const [teams, setTeams] = useState([]);
  const [players, setPlayers] = useState([]);
  const [squads, setSquads] = useState([]);
  const [syncLogs, setSyncLogs] = useState([]);
  const [teamSearch, setTeamSearch] = useState("Celtic");
  const [playerSearch, setPlayerSearch] = useState("a");
  const [selectedTeamSquad, setSelectedTeamSquad] = useState(null);
  const [selectedTeamName, setSelectedTeamName] = useState("");
  const [activeTab, setActiveTab] = useState("players");
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState("");

  async function loadLiveData() {
    try {
      setError("");
      setLoading(true);

      const [
        cacheSummaryResult,
        playerSummaryResult,
        leaguesResult,
        teamsResult,
        playersResult,
        squadsResult,
        logsResult
      ] = await Promise.all([
        getSportmonksCacheSummary(),
        getSportmonksPlayerSummary(),
        getSportmonksLeagues(20),
        getSportmonksTeams(20),
        getSportmonksPlayers(20),
        getSportmonksSquads(20),
        getSportmonksSyncLogs(10)
      ]);

      setCacheSummary(cacheSummaryResult.summary || {});
      setPlayerSummary(playerSummaryResult.summary || {});
      setLeagues(leaguesResult.data || []);
      setTeams(teamsResult.data || []);
      setPlayers(playersResult.data || []);
      setSquads(squadsResult.data || []);
      setSyncLogs(logsResult.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadLiveData();
  }, []);

  async function runTeamAndLeagueSync() {
    try {
      setError("");
      setSyncing(true);

      await syncSportmonksCache();
      await loadLiveData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncing(false);
    }
  }

  async function runPlayerAndSquadSync() {
    try {
      setError("");
      setSyncing(true);

      await syncSportmonksPlayersAndSquads(3);
      await loadLiveData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncing(false);
    }
  }

  async function runTeamSearch() {
    try {
      setError("");
      const result = await searchSportmonksTeams(teamSearch, 20);
      setTeams(result.data || []);
      setActiveTab("teams");
    } catch (err) {
      setError(err.message);
    }
  }

  async function runPlayerSearch() {
    try {
      setError("");
      const result = await searchSportmonksPlayers(playerSearch, 30);
      setPlayers(result.data || []);
      setActiveTab("players");
    } catch (err) {
      setError(err.message);
    }
  }

  async function openTeamSquad(team) {
    try {
      setError("");
      const result = await getSportmonksTeamSquad(team.external_team_id, 100);
      setSelectedTeamName(team.team_name);
      setSelectedTeamSquad(result.data || []);
      setActiveTab("team-squad");
    } catch (err) {
      setError(err.message);
    }
  }

  const chartData = [
    {
      name: "Lig",
      value: Number(cacheSummary?.league_count || 0)
    },
    {
      name: "Takım",
      value: Number(cacheSummary?.team_count || 0)
    },
    {
      name: "Oyuncu",
      value: Number(playerSummary?.player_count || 0)
    },
    {
      name: "Kadro",
      value: Number(playerSummary?.squad_count || 0)
    }
  ];

  return (
    <div>
      <PageTitle
        title="Canlı Veri"
        description="Sportmonks free API verilerini PostgreSQL cache üzerinden görüntüle."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}

      <div className="stat-grid">
        <StatCard title="Lig Cache" value={cacheSummary?.league_count || 0} />
        <StatCard title="Takım Cache" value={cacheSummary?.team_count || 0} />
        <StatCard title="Oyuncu Cache" value={playerSummary?.player_count || 0} />
        <StatCard title="Kadro Cache" value={playerSummary?.squad_count || 0} />
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Canlı Veri Kontrol Merkezi</h3>
          <span>
            Son oyuncu sync: {formatDateTime(playerSummary?.last_player_sync)}
          </span>
        </div>

        <div className="tabs">
          <button className="tab" onClick={loadLiveData}>
            Yenile
          </button>
          <button className="tab" onClick={runTeamAndLeagueSync} disabled={syncing}>
            Lig/Takım Sync
          </button>
          <button className="tab" onClick={runPlayerAndSquadSync} disabled={syncing}>
            Oyuncu/Kadro Sync
          </button>
        </div>

        {syncing && <p className="muted">Sync çalışıyor, lütfen bekle...</p>}

        <div className="chart-box">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={chartData}>
              <XAxis dataKey="name" stroke="#9fbfaf" />
              <YAxis stroke="#9fbfaf" />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0b1f16",
                  border: "1px solid #1d4d35",
                  borderRadius: "10px",
                  color: "#eefdf4"
                }}
              />
              <Bar dataKey="value" name="Kayıt Sayısı" fill="#22c55e" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="search-row">
        <input
          value={playerSearch}
          onChange={(e) => setPlayerSearch(e.target.value)}
          placeholder="Oyuncu ara..."
        />
        <button onClick={runPlayerSearch}>Oyuncu Ara</button>

        <input
          value={teamSearch}
          onChange={(e) => setTeamSearch(e.target.value)}
          placeholder="Takım ara..."
        />
        <button onClick={runTeamSearch}>Takım Ara</button>
      </div>

      <div className="tabs">
        <button
          className={activeTab === "players" ? "tab active" : "tab"}
          onClick={() => setActiveTab("players")}
        >
          Oyuncular
        </button>

        <button
          className={activeTab === "teams" ? "tab active" : "tab"}
          onClick={() => setActiveTab("teams")}
        >
          Takımlar
        </button>

        <button
          className={activeTab === "leagues" ? "tab active" : "tab"}
          onClick={() => setActiveTab("leagues")}
        >
          Ligler
        </button>

        <button
          className={activeTab === "squads" ? "tab active" : "tab"}
          onClick={() => setActiveTab("squads")}
        >
          Kadro Kayıtları
        </button>

        <button
          className={activeTab === "team-squad" ? "tab active" : "tab"}
          onClick={() => setActiveTab("team-squad")}
        >
          Takım Kadrosu
        </button>

        <button
          className={activeTab === "logs" ? "tab active" : "tab"}
          onClick={() => setActiveTab("logs")}
        >
          Sync Logları
        </button>
      </div>

      {activeTab === "players" && (
        <div className="panel">
          <div className="panel-header">
            <h3>Oyuncular</h3>
            <span>{players.length} kayıt</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Oyuncu</th>
                <th>Doğum</th>
                <th>Boy</th>
                <th>Kilo</th>
                <th>Pozisyon</th>
                <th>Sync</th>
              </tr>
            </thead>

            <tbody>
              {players.map((player) => (
                <tr key={player.external_player_id}>
                  <td>
                    <strong>{player.player_name || player.display_name}</strong>
                    <p className="table-subtitle">ID: {player.external_player_id}</p>
                  </td>
                  <td>{player.date_of_birth || "-"}</td>
                  <td>{player.height || "-"}</td>
                  <td>{player.weight || "-"}</td>
                  <td>
                    {player.position_id || "-"} / {player.detailed_position_id || "-"}
                  </td>
                  <td>{formatDateTime(player.last_synced_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {players.length === 0 && <p className="muted">Oyuncu verisi bulunamadı.</p>}
        </div>
      )}

      {activeTab === "teams" && (
        <div className="panel">
          <div className="panel-header">
            <h3>Takımlar</h3>
            <span>{teams.length} kayıt</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Takım</th>
                <th>Kısa Kod</th>
                <th>Kuruluş</th>
                <th>Ülke</th>
                <th>Kadro</th>
              </tr>
            </thead>

            <tbody>
              {teams.map((team) => (
                <tr key={team.external_team_id}>
                  <td>
                    <strong>{team.team_name}</strong>
                    <p className="table-subtitle">ID: {team.external_team_id}</p>
                  </td>
                  <td>{team.short_code || "-"}</td>
                  <td>{team.founded_year || "-"}</td>
                  <td>{team.country_name || team.country_id || "-"}</td>
                  <td>
                    <button onClick={() => openTeamSquad(team)}>
                      Kadroyu Aç
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {teams.length === 0 && <p className="muted">Takım verisi bulunamadı.</p>}
        </div>
      )}

      {activeTab === "leagues" && (
        <div className="panel">
          <div className="panel-header">
            <h3>Ligler</h3>
            <span>{leagues.length} kayıt</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Lig</th>
                <th>Tip</th>
                <th>Ülke</th>
                <th>Sync</th>
              </tr>
            </thead>

            <tbody>
              {leagues.map((league) => (
                <tr key={league.external_league_id}>
                  <td>
                    <strong>{league.league_name}</strong>
                    <p className="table-subtitle">ID: {league.external_league_id}</p>
                  </td>
                  <td>{league.league_type || "-"}</td>
                  <td>{league.country_name || league.country_id || "-"}</td>
                  <td>{formatDateTime(league.last_synced_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {leagues.length === 0 && <p className="muted">Lig verisi bulunamadı.</p>}
        </div>
      )}

      {activeTab === "squads" && (
        <div className="panel">
          <div className="panel-header">
            <h3>Kadro Kayıtları</h3>
            <span>{squads.length} kayıt</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Takım</th>
                <th>Oyuncu</th>
                <th>No</th>
                <th>Kaptan</th>
                <th>Başlangıç</th>
                <th>Bitiş</th>
              </tr>
            </thead>

            <tbody>
              {squads.map((squad) => (
                <tr key={squad.external_squad_id}>
                  <td>{squad.team_name || squad.external_team_id}</td>
                  <td>
                    <strong>{squad.player_name || squad.display_name}</strong>
                    <p className="table-subtitle">ID: {squad.external_player_id}</p>
                  </td>
                  <td>{squad.jersey_number || "-"}</td>
                  <td>{squad.captain ? "Evet" : "Hayır"}</td>
                  <td>{squad.start_date || "-"}</td>
                  <td>{squad.end_date || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {squads.length === 0 && <p className="muted">Kadro verisi bulunamadı.</p>}
        </div>
      )}

      {activeTab === "team-squad" && (
        <div className="panel">
          <div className="panel-header">
            <h3>Takım Kadrosu</h3>
            <span>{selectedTeamName || "Takım seçilmedi"}</span>
          </div>

          {!selectedTeamSquad && (
            <p className="muted">
              Takımlar sekmesinden “Kadroyu Aç” butonuna bas.
            </p>
          )}

          {selectedTeamSquad && (
            <table>
              <thead>
                <tr>
                  <th>Oyuncu</th>
                  <th>Forma No</th>
                  <th>Kaptan</th>
                  <th>Pozisyon</th>
                  <th>Sözleşme</th>
                </tr>
              </thead>

              <tbody>
                {selectedTeamSquad.map((squad) => (
                  <tr key={squad.external_squad_id}>
                    <td>
                      <strong>{squad.player_name || squad.display_name}</strong>
                      <p className="table-subtitle">ID: {squad.external_player_id}</p>
                    </td>
                    <td>{squad.jersey_number || "-"}</td>
                    <td>{squad.captain ? "Evet" : "Hayır"}</td>
                    <td>
                      {squad.position_id || "-"} / {squad.detailed_position_id || "-"}
                    </td>
                    <td>
                      {squad.start_date || "-"} → {squad.end_date || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {activeTab === "logs" && (
        <div className="panel">
          <div className="panel-header">
            <h3>Sync Logları</h3>
            <span>{syncLogs.length} kayıt</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Tip</th>
                <th>Durum</th>
                <th>Bulunan</th>
                <th>Kaydedilen</th>
                <th>Başlangıç</th>
                <th>Bitiş</th>
              </tr>
            </thead>

            <tbody>
              {syncLogs.map((log, index) => (
                <tr key={index}>
                  <td>{log.sync_type}</td>
                  <td>{log.status}</td>
                  <td>{log.records_found}</td>
                  <td>{log.records_inserted_or_updated}</td>
                  <td>{formatDateTime(log.started_at)}</td>
                  <td>{formatDateTime(log.finished_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {syncLogs.length === 0 && <p className="muted">Sync log bulunamadı.</p>}
        </div>
      )}
    </div>
  );
}

function CoachPage() {
  const [message, setMessage] = useState("Salah alınır mı?");
  const [chat, setChat] = useState([]);
  const [loading, setLoading] = useState(false);
  const [examples, setExamples] = useState(defaultCoachExamples);

  useEffect(() => {
    async function loadExamples() {
      try {
        const data = await apiGet("/api/v1/coach/examples");
        if (Array.isArray(data.examples) && data.examples.length > 0) {
          setExamples(data.examples);
        }
      } catch {
        setExamples(defaultCoachExamples);
      }
    }

    loadExamples();
  }, []);

  async function send(customMessage) {
    const finalMessage = customMessage || message;

    if (!finalMessage.trim()) return;

    setMessage("");
    setChat((prev) => [
      ...prev,
      {
        role: "user",
        text: finalMessage
      }
    ]);

    setLoading(true);

    try {
      const data = await apiPost("/api/v1/coach/chat", {
        message: finalMessage,
        season: "2024/2025",
        competition: "EPL",
        save_analysis: false,
        save_log: true
      });

      setChat((prev) => [
        ...prev,
        {
          role: "ai",
          text: data.answer,
          intent: data.intent,
          detectedPlayer: data.detected_player_name,
          suggestedActions: data.suggested_actions || []
        }
      ]);
    } catch (err) {
      setChat((prev) => [
        ...prev,
        {
          role: "ai",
          text: err.message,
          intent: "error",
          detectedPlayer: null,
          suggestedActions: []
        }
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <PageTitle
        title="AI Koç"
        description="Doğal dille soru sor. AI Koç analiz motorlarını kullanarak cevap verir."
      />

      <div className="coach-layout">
        <div className="chat-panel coach-main">
          <div className="chat-messages">
            {chat.length === 0 && (
              <div className="empty-chat">
                Örnek: “Salah alınır mı?”, “Riskli adayları göster”, “Forvet oyuncusu öner”
              </div>
            )}

            {chat.map((item, index) => (
              <div key={index} className={item.role === "user" ? "message user" : "message ai"}>
                <strong>{item.role === "user" ? "Sen" : "AI Koç"}</strong>

                {item.role === "ai" && (
                  <div className="message-meta">
                    {item.intent && <span>Niyet: {item.intent}</span>}
                    {item.detectedPlayer && <span>Oyuncu: {item.detectedPlayer}</span>}
                  </div>
                )}

                <p>{item.text}</p>

                {item.role === "ai" && item.suggestedActions?.length > 0 && (
                  <div className="action-row">
                    {item.suggestedActions.slice(0, 4).map((action) => (
                      <button
                        key={action}
                        className="action-chip"
                        onClick={() => send(action)}
                      >
                        {action}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {loading && <div className="message ai">AI Koç düşünüyor...</div>}
          </div>

          <div className="chat-input">
            <input
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") send();
              }}
              placeholder="Sorunu yaz..."
            />
            <button onClick={() => send()}>Gönder</button>
          </div>
        </div>

        <aside className="coach-side">
          <div className="coach-status-card">
            <h3>AI Koç Modu</h3>
            <p>
              Bu ekran şimdilik yerel analiz motorlarını kullanır. Oyuncu raporu,
              risk, aday listesi ve açıklama cevapları üretir.
            </p>
          </div>

          <div className="coach-status-card">
            <h3>Örnek Sorular</h3>

            <div className="example-list">
              {examples.map((example) => (
                <button
                  key={example}
                  className="example-chip"
                  onClick={() => send(example)}
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

function ReportsPage({ onComparePlayer }) {
  const [reports, setReports] = useState([]);
  const [selectedCard, setSelectedCard] = useState(null);
  const [selectedReportId, setSelectedReportId] = useState(null);
  const [error, setError] = useState("");
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const data = await apiGet("/api/v1/reports/final/latest", {
          limit: 30
        });

        setReports(data.reports || []);
      } catch (err) {
        setError(err.message);
      }
    }

    load();
  }, []);

  async function openReport(report) {
    try {
      setError("");
      setDetailLoading(true);
      setSelectedReportId(report.id);

      const data = await apiGet("/api/v1/player/card", {
        name: report.player_name,
        season: report.season || "2024/2025",
        competition: report.competition || "EPL",
        save: false
      });

      setSelectedCard(data.card);
    } catch (err) {
      setError(err.message);
    } finally {
      setDetailLoading(false);
    }
  }

  return (
    <div>
      <PageTitle
        title="Rapor Geçmişi"
        description="Kaydedilmiş final raporlara tıkla, detay kartını sağda görüntüle."
      />

      {error && <ErrorBox message={error} />}

      <div className="report-layout">
        <div className="panel report-table-panel">
          <div className="panel-header">
            <h3>Kaydedilmiş Raporlar</h3>
            <span>{reports.length} kayıt</span>
          </div>

          <table>
            <thead>
              <tr>
                <th>Oyuncu</th>
                <th>Pozisyon</th>
                <th>Final</th>
                <th>Risk</th>
                <th>Karar</th>
                <th>Tarih</th>
              </tr>
            </thead>

            <tbody>
              {reports.map((item) => (
                <tr
                  key={item.id}
                  className={selectedReportId === item.id ? "report-row active" : "report-row"}
                  onClick={() => openReport(item)}
                >
                  <td>
                    <strong>{item.player_name}</strong>
                    <p className="table-subtitle">{item.competition} • {item.season}</p>
                  </td>
                  <td>{item.position_group}</td>
                  <td className={scoreClass(item.final_scout_score)}>
                    {formatScore(item.final_scout_score)}
                  </td>
                  <td className={scoreClass(item.total_risk_score, true)}>
                    {formatScore(item.total_risk_score)}
                  </td>
                  <td>{item.decision_label}</td>
                  <td>{formatDateTime(item.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {reports.length === 0 && <p className="muted">Henüz rapor yok.</p>}
        </div>

        {detailLoading ? (
          <LoadingBox />
        ) : (
          <PlayerCard card={selectedCard} onComparePlayer={onComparePlayer} />
        )}
      </div>
    </div>
  );
}

function SystemPage() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const data = await apiGet("/api/v1/health");
        setHealth(data);
      } catch (err) {
        setError(err.message);
      }
    }

    load();
  }, []);

  if (error) return <ErrorBox message={error} />;
  if (!health) return <LoadingBox />;

  return (
    <div>
      <PageTitle
        title="Sistem Sağlığı"
        description="API, veritabanı ve kayıt durumunu kontrol et."
      />

      <div className="system-health-grid">
        <div className="panel system-main-card">
          <h3>Durum</h3>

          <div className="health-status-row">
            <span className="online-dot"></span>
            <div>
              <strong>API</strong>
              <p>{health.ok ? "Aktif" : "Sorun var"}</p>
            </div>
          </div>

          <div className="health-status-row">
            <span className={health.database ? "online-dot" : "offline-dot"}></span>
            <div>
              <strong>Veritabanı</strong>
              <p>{health.database ? "Bağlı" : "Bağlantı yok"}</p>
            </div>
          </div>
        </div>

        <div className="panel system-info-card">
          <h3>Sistem Notu</h3>
          <p>
            Bu ekran backend API ve PostgreSQL tablolarının genel durumunu gösterir.
            Kayıt sayıları arttıkça dashboard, rapor geçmişi ve AI Koç ekranları daha dolu çalışır.
          </p>
        </div>
      </div>

      <div className="stat-grid">
        {Object.entries(health.counts || {}).map(([key, value]) => (
          <StatCard key={key} title={healthLabel(key)} value={value} />
        ))}
      </div>
    </div>
  );
}

function MainPage({ activePage, onNavigate, onComparePlayer, compareInitialPlayer }) {
  if (activePage === "dashboard") {
    return (
      <DashboardPage
        onNavigate={onNavigate}
        onComparePlayer={onComparePlayer}
      />
    );
  }

  if (activePage === "search") return <PlayerSearchPage onComparePlayer={onComparePlayer} />;
  if (activePage === "compare") return <ComparisonPage initialLeftName={compareInitialPlayer} />;
  if (activePage === "shortlist") return <TransferCandidatesPage onComparePlayer={onComparePlayer} />;
  if (activePage === "coach") return <CoachPage />;
  if (activePage === "live-data") return <LiveDataPage />;
  if (activePage === "global-search") return <GlobalSearchPage />;
  if (activePage === "scout-panel") return <ScoutPanelPage />;
  if (activePage === "performance-stats") return <PerformanceStatsPage />;
  if (activePage === "player-compare") return <PlayerComparePage />;
  if (activePage === "player-report") return <PlayerReportPage />;
  if (activePage === "team-fit") return <TeamFitPage />;
  if (activePage === "data-quality") return <DataQualityPage />;
  if (activePage === "data-expansion") return <DataExpansionPage />;
  if (activePage === "reports") return <ReportsPage onComparePlayer={onComparePlayer} />;
  if (activePage === "system") return <SystemPage />;

  return <DashboardPage onNavigate={onNavigate} onComparePlayer={onComparePlayer} />;
}

export default function App() {
  const [activePage, setActivePage] = useState("dashboard");
  const [compareInitialPlayer, setCompareInitialPlayer] = useState("Mohamed Salah");

  function handleComparePlayer(playerName) {
    setCompareInitialPlayer(playerName);
    setActivePage("compare");
  }

  return (
    <div className="app-shell">
      <Sidebar activePage={activePage} setActivePage={setActivePage} />

      <main className="main-area">
        <Topbar />
        <section className="content">
          <MainPage
            activePage={activePage}
            onNavigate={setActivePage}
            onComparePlayer={handleComparePlayer}
            compareInitialPlayer={compareInitialPlayer}
          />
        </section>
      </main>
    </div>
  );
}