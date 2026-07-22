import { useEffect, useState } from "react";

import {
  searchTeamsForTeamFit,
  analyzeTeamFit,
  getTeamFitWeightProfiles,
} from "../services/unifiedTeamFitApi.js";

const DEFAULT_WEIGHT_PROFILES = [
  {
    mode: "auto",
    label: "Otomatik pozisyon profili",
    description: "Seçilen pozisyona göre otomatik ağırlıklandırma yapar.",
  },
  {
    mode: "attacking",
    label: "Hücum odaklı",
    description: "Skor katkısı ve hücum performansını öne çıkarır.",
  },
  {
    mode: "low_cost",
    label: "Düşük maliyet odaklı",
    description: "Piyasa değeri ve fırsat maliyetini öne çıkarır.",
  },
  {
    mode: "data_confidence",
    label: "Veri güveni odaklı",
    description: "Kaynak ve performans verisi güvenini öne çıkarır.",
  },
  {
    mode: "youth",
    label: "Genç potansiyel",
    description: "Yaş ve gelişim potansiyelini öne çıkarır.",
  },
  {
    mode: "safe",
    label: "Güvenli tercih",
    description: "Süreklilik, veri güveni ve düşük risk mantığını öne çıkarır.",
  },
];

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

function hasValue(value) {
  return value !== null && value !== undefined && value !== "";
}

function formatNumber(value) {
  if (!hasValue(value)) {
    return "-";
  }

  const number = Number(value);

  if (Number.isNaN(number)) {
    return String(value);
  }

  return number.toLocaleString("tr-TR");
}

function formatMoney(value, currency = "EUR") {
  if (!hasValue(value)) {
    return "-";
  }

  const number = Number(value);

  if (Number.isNaN(number)) {
    return `${value} ${currency || ""}`;
  }

  return `${number.toLocaleString("tr-TR")} ${currency || ""}`;
}

function toNumber(value, defaultValue = 0) {
  if (!hasValue(value)) {
    return defaultValue;
  }

  const number = Number(value);

  if (Number.isNaN(number)) {
    return defaultValue;
  }

  return number;
}

function FitStatCard({ title, value, subtitle }) {
  return (
    <div className="stat-card">
      <p>{title}</p>
      <h3>{value ?? "-"}</h3>
      <span>{subtitle}</span>
    </div>
  );
}

function PositionMatchBadge({ player, large = false }) {
  const isMatch = Boolean(player?.position_match);

  return (
    <span
      className={
        isMatch
          ? large
            ? "position-badge match large"
            : "position-badge match"
          : large
            ? "position-badge alternative large"
            : "position-badge alternative"
      }
    >
      {isMatch ? "✅ Pozisyon Uyumlu" : "⚠️ Pozisyon Dışı Alternatif"}
    </span>
  );
}

function getMissingDataWarnings(player) {
  if (!player) {
    return [];
  }

  const warnings = [];

  if (!hasValue(player.age)) {
    warnings.push({
      key: "age",
      label: "Yaş bilgisi eksik",
      level: "medium",
      detail: "Yaş olmadığı için gelişim potansiyeli daha düşük güvenle yorumlanır.",
    });
  }

  if (!hasValue(player.primary_position) && !hasValue(player.detailed_position)) {
    warnings.push({
      key: "position",
      label: "Pozisyon bilgisi eksik",
      level: "high",
      detail: "Pozisyon bilgisi eksikse takım ihtiyacına uyum daha zayıf hesaplanır.",
    });
  }

  if (!hasValue(player.latest_market_value)) {
    warnings.push({
      key: "market_value",
      label: "Piyasa değeri eksik",
      level: "medium",
      detail: "Piyasa değeri eksikse maliyet/fırsat analizi sınırlı kalır.",
    });
  }

  const minutes = toNumber(player.total_minutes, 0);
  const appearances = toNumber(player.total_appearances, 0);

  if (minutes <= 0 && appearances <= 0) {
    warnings.push({
      key: "performance",
      label: "Performans verisi eksik",
      level: "high",
      detail: "Dakika ve maç verisi olmadığı için performans yorumu düşük güvenlidir.",
    });
  } else if (minutes > 0 && minutes < 300) {
    warnings.push({
      key: "low_minutes",
      label: "Dakika verisi düşük",
      level: "medium",
      detail: "Oyuncunun süre verisi sınırlı olduğu için performans yorumu dikkatli okunmalı.",
    });
  }

  const sourceCodes = String(player.source_codes || "").toUpperCase();

  if (!sourceCodes.includes("TRANSFERMARKT")) {
    warnings.push({
      key: "transfermarkt",
      label: "Transfermarkt kaynağı yok",
      level: "low",
      detail: "Transfermarkt kaynağı yoksa piyasa ve profil güveni daha sınırlı olabilir.",
    });
  }

  if (!player.has_performance_data) {
    warnings.push({
      key: "has_performance_data",
      label: "Performans işareti zayıf",
      level: "medium",
      detail: "Backend bu oyuncuda güçlü performans verisi görmedi.",
    });
  }

  return warnings;
}

function MissingDataBadges({ player, compact = false }) {
  const warnings = getMissingDataWarnings(player);

  if (warnings.length === 0) {
    return (
      <div className={compact ? "missing-data-box compact good" : "missing-data-box good"}>
        <strong>✅ Veri durumu iyi</strong>
        <p>Bu oyuncuda temel analiz için kritik veri eksikleri görünmüyor.</p>
      </div>
    );
  }

  return (
    <div className={compact ? "missing-data-box compact warning" : "missing-data-box warning"}>
      <strong>⚠️ Eksik Veri</strong>

      <div className="missing-data-chip-row">
        {warnings.slice(0, compact ? 3 : 8).map((warning) => (
          <span
            key={warning.key}
            className={`missing-data-chip ${warning.level}`}
            title={warning.detail}
          >
            {warning.label}
          </span>
        ))}
      </div>

      {!compact && (
        <div className="missing-data-detail-list">
          {warnings.map((warning) => (
            <p key={warning.key}>
              • <b>{warning.label}:</b> {warning.detail}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

function buildShortScoutReason(player) {
  if (!player) {
    return "-";
  }

  const reasons = [];

  if (player.position_match) {
    reasons.push("pozisyon ihtiyacıyla doğrudan uyumlu");
  } else {
    reasons.push("pozisyon dışı ama izlenebilir alternatif");
  }

  const age = toNumber(player.age, null);

  if (age !== null) {
    if (age <= 21) {
      reasons.push("çok genç ve gelişim potansiyeli yüksek");
    } else if (age <= 24) {
      reasons.push("genç ve gelişime açık");
    } else if (age <= 28) {
      reasons.push("performans yaşında");
    } else {
      reasons.push("tecrübeli profil");
    }
  }

  const marketValue = toNumber(player.latest_market_value, null);

  if (marketValue !== null) {
    if (marketValue <= 5_000_000) {
      reasons.push("maliyet/fırsat dengesi güçlü");
    } else if (marketValue <= 15_000_000) {
      reasons.push("orta maliyetli aday");
    } else if (marketValue <= 50_000_000) {
      reasons.push("yüksek kalite ama maliyeti dikkat gerektiriyor");
    }
  }

  const minutes = toNumber(player.total_minutes, 0);
  const contribution = toNumber(player.goal_contributions, 0);
  const contributionPer90 = toNumber(player.goal_contributions_per_90, 0);

  if (minutes >= 1800) {
    reasons.push("düzenli süre almış");
  } else if (minutes >= 900) {
    reasons.push("anlamlı seviyede süre almış");
  }

  if (contribution >= 15) {
    reasons.push("gol/asist katkısı güçlü");
  } else if (contribution >= 8) {
    reasons.push("skor katkısı iyi");
  } else if (contributionPer90 >= 0.35) {
    reasons.push("90 dakika başına katkısı dikkat çekiyor");
  }

  const scoutScore = toNumber(player.scout_score_v2, 0);
  const teamFitScore = toNumber(player.team_fit_score, 0);

  if (teamFitScore >= 80) {
    reasons.push("Team Fit skoru çok yüksek");
  } else if (teamFitScore >= 70) {
    reasons.push("Team Fit skoru güçlü");
  }

  if (scoutScore >= 80) {
    reasons.push("Scout v2 skoru çok güçlü");
  } else if (scoutScore >= 70) {
    reasons.push("Scout v2 skoru iyi");
  }

  const warnings = getMissingDataWarnings(player);

  if (warnings.length >= 3) {
    reasons.push("ancak veri eksikleri nedeniyle dikkatli incelenmeli");
  }

  const uniqueReasons = [...new Set(reasons)].slice(0, 4);

  if (uniqueReasons.length === 0) {
    return "Bu oyuncu için kısa scout açıklaması üretmek için veri sınırlı.";
  }

  return `${uniqueReasons.join(", ")} olduğu için takip listesine alınabilir.`;
}

function TeamCard({ team, selected, onClick }) {
  return (
    <button
      type="button"
      className={selected ? "report-candidate-card selected" : "report-candidate-card"}
      onClick={onClick}
    >
      <div>
        <strong>{team.team_name}</strong>
        <p>{team.country_name || "-"}</p>
        <span>Kaynak: {team.source_code || "-"}</span>
        <span>Veri kalitesi: {team.data_quality_level ?? "-"}</span>
      </div>
    </button>
  );
}

function PlayerFitCard({ player, selected, onClick }) {
  const decision = player.team_fit_decision || {};
  const missingDataWarnings = getMissingDataWarnings(player);
  const weightProfile = player.weight_profile || {};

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

        <PositionMatchBadge player={player} />

        {weightProfile.profile_name && (
          <span className="weight-profile-mini">
            ⚖️ {weightProfile.profile_name}
          </span>
        )}

        {missingDataWarnings.length > 0 && (
          <span className="card-warning-line">
            ⚠️ {missingDataWarnings.length} eksik veri uyarısı
          </span>
        )}

        <div className="short-scout-reason compact">
          <strong>Neden aday?</strong>
          <p>{buildShortScoutReason(player)}</p>
        </div>

        <span>
          Team Fit: {player.team_fit_score ?? "-"} • Scout v2:{" "}
          {player.scout_score_v2 ?? "-"} • Grade: {player.scout_grade_v2 || "-"}
        </span>

        <span>
          Confidence: {player.team_fit_confidence || "-"} •{" "}
          {decision.decision || "-"}
        </span>

        <span>
          Yaş: {player.age ?? "-"} • Değer:{" "}
          {formatMoney(player.latest_market_value, player.latest_market_value_currency)}
        </span>
      </div>

      <div className="decision-badge">
        {player.team_fit_score ?? 0}
      </div>
    </button>
  );
}

function PositionQuickButtons({ selectedPosition, onSelect }) {
  const options = [
    { label: "Kanat", value: "kanat" },
    { label: "Forvet", value: "forvet" },
    { label: "Orta Saha", value: "orta saha" },
    { label: "10 Numara", value: "10 numara" },
    { label: "Ön Libero", value: "ön libero" },
    { label: "Stoper", value: "stoper" },
    { label: "Bek", value: "bek" },
    { label: "Kaleci", value: "kaleci" },
  ];

  return (
    <div className="report-filter-row">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={
            selectedPosition === option.value
              ? "filter-pill active"
              : "filter-pill"
          }
          onClick={() => onSelect(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

function WeightProfileSelector({
  profiles,
  selectedMode,
  onSelect,
}) {
  const activeProfiles = profiles && profiles.length > 0 ? profiles : DEFAULT_WEIGHT_PROFILES;

  return (
    <div className="weight-mode-panel">
      <div className="panel-header">
        <h3>Ağırlık Profili</h3>
        <span>kullanıcı seçimi</span>
      </div>

      <p className="weight-mode-helper">
        Bu seçim Team Fit skorunun hangi mantıkla hesaplanacağını belirler.
        Örneğin hücum odaklı seçersen performans/skor katkısı daha fazla önem kazanır.
      </p>

      <div className="weight-mode-grid">
        {activeProfiles.map((profile) => (
          <button
            key={profile.mode}
            type="button"
            className={
              selectedMode === profile.mode
                ? "weight-mode-card active"
                : "weight-mode-card"
            }
            onClick={() => onSelect(profile.mode)}
          >
            <strong>{profile.label}</strong>
            <p>{profile.description}</p>
            <span>{profile.mode}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function ResultFilterToolbar({
  resultFilter,
  setResultFilter,
  sortMode,
  setSortMode,
  totalCount,
  visibleCount,
}) {
  return (
    <div className="team-fit-toolbar">
      <div>
        <strong>Sonuç Filtreleri</strong>
        <p>
          Gösterilen: {visibleCount} / {totalCount}
        </p>
      </div>

      <div className="team-fit-filter-row">
        <button
          type="button"
          className={resultFilter === "all" ? "filter-pill active" : "filter-pill"}
          onClick={() => setResultFilter("all")}
        >
          Tümü
        </button>

        <button
          type="button"
          className={resultFilter === "match" ? "filter-pill active" : "filter-pill"}
          onClick={() => setResultFilter("match")}
        >
          Pozisyon Uyumlu
        </button>

        <button
          type="button"
          className={resultFilter === "alternative" ? "filter-pill active" : "filter-pill"}
          onClick={() => setResultFilter("alternative")}
        >
          Pozisyon Dışı Alternatif
        </button>
      </div>

      <label className="team-fit-sort-label">
        Sıralama
        <select
          value={sortMode}
          onChange={(event) => setSortMode(event.target.value)}
        >
          <option value="team-fit">Team Fit yüksekten düşüğe</option>
          <option value="scout-v2">Scout v2 yüksekten düşüğe</option>
          <option value="youngest">En genç adaylar</option>
          <option value="cheapest">En düşük piyasa değeri</option>
          <option value="minutes">En çok süre alanlar</option>
          <option value="contribution">En yüksek G+A</option>
        </select>
      </label>
    </div>
  );
}

function WeightProfilePanel({ weightProfile, compact = false }) {
  if (!weightProfile) {
    return null;
  }

  const weights = weightProfile.weights || {};
  const entries = [
    { key: "position", label: "Pozisyon", value: weights.position },
    { key: "age", label: "Yaş", value: weights.age },
    { key: "market", label: "Piyasa", value: weights.market },
    { key: "performance", label: "Performans", value: weights.performance },
    { key: "source", label: "Veri Güveni", value: weights.source },
  ];

  return (
    <div className={compact ? "weight-profile-panel compact" : "weight-profile-panel"}>
      <div className="weight-profile-header">
        <div>
          <strong>⚖️ {weightProfile.profile_name || "Ağırlık profili"}</strong>
          <p>{weightProfile.description || "Bu analiz pozisyona göre ağırlıklandırıldı."}</p>
        </div>

        <span>{weightProfile.need_group || "general"}</span>
      </div>

      <div className="weight-profile-grid">
        {entries.map((item) => (
          <div key={item.key} className="weight-profile-card">
            <p>{item.label}</p>
            <h3>{item.value ?? "-"}</h3>
          </div>
        ))}
      </div>
    </div>
  );
}

function TopCandidateCard({ player, rank, selected, onClick }) {
  const decision = player.team_fit_decision || {};
  const warningCount = getMissingDataWarnings(player).length;
  const weightProfile = player.weight_profile || {};

  return (
    <button
      type="button"
      className={selected ? "top-candidate-card selected" : "top-candidate-card"}
      onClick={onClick}
    >
      <div className="rank-medal">
        {rank}
      </div>

      <div className="top-candidate-content">
        <strong>{player.player_name}</strong>

        <p>
          {player.current_team_name || "-"} • {player.primary_position || "-"}
        </p>

        <PositionMatchBadge player={player} />

        {weightProfile.profile_name && (
          <span className="weight-profile-mini">
            ⚖️ {weightProfile.profile_name}
          </span>
        )}

        {warningCount > 0 && (
          <span className="card-warning-line">
            ⚠️ {warningCount} eksik veri uyarısı
          </span>
        )}

        <div className="short-scout-reason">
          <strong>Neden iyi aday?</strong>
          <p>{buildShortScoutReason(player)}</p>
        </div>

        <div className="top-candidate-score-row">
          <span>
            Team Fit
            <b>{player.team_fit_score ?? "-"}</b>
          </span>

          <span>
            Scout v2
            <b>{player.scout_score_v2 ?? "-"}</b>
          </span>

          <span>
            Grade
            <b>{player.scout_grade_v2 || "-"}</b>
          </span>
        </div>

        <p className="top-candidate-decision">
          {decision.decision || "-"}
        </p>
      </div>
    </button>
  );
}

function TopCandidatesPanel({ players, selectedPlayer, onSelectPlayer }) {
  if (!players || players.length === 0) {
    return null;
  }

  const topPlayers = players.slice(0, 3);

  return (
    <div className="panel top-candidates-panel">
      <div className="panel-header">
        <h3>En İyi 3 Aday</h3>
        <span>mevcut filtre ve sıralamaya göre</span>
      </div>

      <div className="top-candidate-grid">
        {topPlayers.map((player, index) => (
          <TopCandidateCard
            key={player.id}
            player={player}
            rank={index + 1}
            selected={selectedPlayer?.id === player.id}
            onClick={() => onSelectPlayer(player)}
          />
        ))}
      </div>
    </div>
  );
}

function AnalysisMetaPanel({ analysisMeta }) {
  if (!analysisMeta) {
    return (
      <div className="note-box">
        <strong>Analiz Bilgisi</strong>
        <p>
          Henüz analiz yapılmadı. Takım seçip pozisyon ihtiyacını belirledikten
          sonra “Takım Uyumu Analiz Et” butonuna bas.
        </p>
      </div>
    );
  }

  const positionTerms = analysisMeta.position_terms || [];

  return (
    <>
      <div className="note-box">
        <strong>Analiz Bilgisi</strong>

        <p>
          Takım: {analysisMeta.team_name || "-"} • İhtiyaç:{" "}
          {analysisMeta.position_need || "-"} • Aday sayısı:{" "}
          {analysisMeta.count ?? 0}
        </p>

        <p>
          Seçilen profil modu: {analysisMeta.weight_profile_mode || "auto"} •
          Maksimum piyasa değeri:{" "}
          {formatMoney(analysisMeta.max_market_value, "EUR")} • Maksimum yaş:{" "}
          {analysisMeta.preferred_age_max || "-"}
        </p>

        <p>
          Backend pozisyon terimleri:{" "}
          {positionTerms.length > 0 ? positionTerms.join(", ") : "-"}
        </p>
      </div>

      <WeightProfilePanel
        weightProfile={analysisMeta.weight_profile}
        compact
      />
    </>
  );
}

function buildBestProfileRecommendation(comparisonRows) {
  const validRows = comparisonRows
    .filter((row) => row.ok && hasValue(row.team_fit_score))
    .map((row) => ({
      ...row,
      numericScore: toNumber(row.team_fit_score, 0),
    }))
    .sort((a, b) => b.numericScore - a.numericScore);

  if (validRows.length === 0) {
    return null;
  }

  const best = validRows[0];
  const second = validRows[1] || null;
  const difference = second ? best.numericScore - second.numericScore : null;

  let strengthLabel = "yakın farkla öne çıkıyor";
  let explanation = "Profil skorları birbirine yakın. Bu oyuncu için tek profile bağlı kalmadan detaylı scout incelemesi yapılmalı.";

  if (difference === null) {
    strengthLabel = "tek başarılı profil";
    explanation = "Bu oyuncu için yalnızca bir profilde sağlıklı skor üretildi.";
  } else if (difference >= 8) {
    strengthLabel = "çok belirgin şekilde öne çıkıyor";
    explanation = "Bu profil diğer profillere göre ciddi skor farkı oluşturdu. Oyuncunun bu profil mantığıyla değerlendirilmesi daha doğru olur.";
  } else if (difference >= 4) {
    strengthLabel = "belirgin şekilde öne çıkıyor";
    explanation = "Bu profil diğer profillere göre daha güçlü Team Fit skoru verdi.";
  } else if (difference >= 1.5) {
    strengthLabel = "hafif farkla öne çıkıyor";
    explanation = "Bu profil en yüksek skoru verdi fakat fark çok büyük değil. İkinci profil de dikkate alınmalı.";
  }

  return {
    best,
    second,
    difference,
    strengthLabel,
    explanation,
  };
}

function BestProfileRecommendationPanel({ comparisonRows }) {
  const recommendation = buildBestProfileRecommendation(comparisonRows);

  if (!recommendation) {
    return null;
  }

  const { best, second, difference, strengthLabel, explanation } = recommendation;

  return (
    <div className="best-profile-recommendation">
      <div className="best-profile-badge">🏆 En uygun profil</div>

      <div>
        <h4>{best.label}</h4>
        <p>
          Bu oyuncu en iyi <b>{best.label}</b> profilinde parlıyor.
          Bu profil <b>{best.team_fit_score}</b> Team Fit skoru ile {strengthLabel}.
        </p>

        <p>{explanation}</p>

        {second && (
          <p>
            En yakın ikinci profil: <b>{second.label}</b> ({second.team_fit_score}).
            Fark: <b>{difference.toFixed(2)}</b> puan.
          </p>
        )}
      </div>
    </div>
  );
}

function ProfileComparisonPanel({
  player,
  comparisonRows,
  loading,
  error,
  onCompare,
}) {
  return (
    <div className="profile-comparison-box">
      <div className="profile-comparison-actions">
        <div>
          <strong>Aynı Oyuncu / Farklı Profil Skorları</strong>
          <p>
            Bu işlem seçili oyuncuyu auto, hücum, düşük maliyet, veri güveni,
            genç potansiyel ve güvenli tercih profillerinde tekrar analiz eder.
          </p>
        </div>

        <button type="button" onClick={onCompare} disabled={loading || !player}>
          {loading ? "Karşılaştırılıyor..." : "Profilleri Karşılaştır"}
        </button>
      </div>

      {error && <div className="mini-error-box">{error}</div>}

      {comparisonRows.length > 0 && (
        <>
          <BestProfileRecommendationPanel comparisonRows={comparisonRows} />

          <div className="profile-comparison-table">
            <div className="profile-comparison-row header">
              <span>Profil</span>
              <span>Team Fit</span>
              <span>Karar</span>
              <span>Güven</span>
            </div>

            {comparisonRows.map((row) => (
              <div
                key={row.mode}
                className={
                  row.ok
                    ? "profile-comparison-row"
                    : "profile-comparison-row failed"
                }
              >
                <span>
                  <strong>{row.label}</strong>
                  <small>{row.profile_name || row.mode}</small>
                </span>

                <span>
                  <b>{row.team_fit_score ?? "-"}</b>
                </span>

                <span>{row.decision || row.message || "-"}</span>

                <span>{row.confidence || "-"}</span>
              </div>
            ))}
          </div>
        </>
      )}

      {comparisonRows.length === 0 && !loading && (
        <p className="profile-comparison-empty">
          Karşılaştırma henüz yapılmadı.
        </p>
      )}
    </div>
  );
}

function TeamFitDetailPanel({
  player,
  profileComparison,
  profileComparisonLoading,
  profileComparisonError,
  onCompareProfiles,
}) {
  if (!player) {
    return (
      <div className="panel empty-panel">
        Soldan bir oyuncu seç. Takım uyumu detayı burada görünecek.
      </div>
    );
  }

  const decision = player.team_fit_decision || {};
  const breakdown = player.team_fit_breakdown || [];

  return (
    <>
      <div className="panel player-detail-panel">
        <div className="player-header large">
          <div>
            <p className="eyebrow">Takım Uyumu Adayı</p>
            <h3>{player.player_name}</h3>
            <p>
              {player.current_team_name || "-"} • {player.primary_position || "-"} /{" "}
              {player.detailed_position || "-"}
            </p>

            <PositionMatchBadge player={player} large />
          </div>

          <div className="decision-badge big">
            {player.team_fit_score ?? 0}
          </div>
        </div>

        <div className="mini-grid">
          <div className="mini-card">
            <p>Team Fit</p>
            <h3>{player.team_fit_score ?? "-"}</h3>
          </div>

          <div className="mini-card">
            <p>Scout v2</p>
            <h3>{player.scout_score_v2 ?? "-"}</h3>
          </div>

          <div className="mini-card">
            <p>Grade</p>
            <h3>{player.scout_grade_v2 || "-"}</h3>
          </div>

          <div className="mini-card">
            <p>Confidence</p>
            <h3>{player.team_fit_confidence || "-"}</h3>
          </div>
        </div>

        <div className="mini-grid">
          <div className="mini-card">
            <p>Pozisyon Durumu</p>
            <h3>{player.position_match ? "Uyumlu" : "Alternatif"}</h3>
          </div>

          <div className="mini-card">
            <p>Yaş</p>
            <h3>{player.age ?? "-"}</h3>
          </div>

          <div className="mini-card">
            <p>Uyruk</p>
            <h3>{player.nationality_country || "-"}</h3>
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
        </div>

        <div className="note-box">
          <strong>Pozisyon Açıklaması</strong>
          <p>{player.position_match_label || "-"}</p>
        </div>
      </div>

      <div className="panel weight-profile-detail-panel">
        <div className="panel-header">
          <h3>Skor Ağırlık Profili</h3>
          <span>seçilen hesaplama mantığı</span>
        </div>

        <WeightProfilePanel weightProfile={player.weight_profile} />
      </div>

      <div className="panel profile-comparison-panel">
        <div className="panel-header">
          <h3>Profil Karşılaştırması</h3>
          <span>aynı oyuncu / farklı ağırlık</span>
        </div>

        <ProfileComparisonPanel
          player={player}
          comparisonRows={profileComparison}
          loading={profileComparisonLoading}
          error={profileComparisonError}
          onCompare={onCompareProfiles}
        />
      </div>

      <div className="panel decision-panel">
        <div className="panel-header">
          <h3>Takım Uyumu Kararı</h3>
          <span>KOÇ AI Team Fit v1</span>
        </div>

        <div className="decision-result">
          <h2>{decision.decision || "-"}</h2>
          <p>{decision.recommendation || "-"}</p>
        </div>
      </div>

      <div className="panel scout-reason-panel">
        <div className="panel-header">
          <h3>Neden İyi Aday?</h3>
          <span>kısa scout yorumu</span>
        </div>

        <div className="short-scout-reason detail">
          <strong>Kısa Açıklama</strong>
          <p>{buildShortScoutReason(player)}</p>
        </div>
      </div>

      <div className="panel missing-data-panel">
        <div className="panel-header">
          <h3>Eksik Veri Kontrolü</h3>
          <span>güven uyarıları</span>
        </div>

        <MissingDataBadges player={player} />
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Takım Uyumu Özeti</h3>
          <span>otomatik yorum</span>
        </div>

        <div className="note-box">
          <strong>Özet</strong>
          <p>{player.team_fit_summary || "-"}</p>
        </div>
      </div>

      <div className="panel report-quality-panel good">
        <div className="panel-header">
          <h3>Team Fit Kırılımı</h3>
          <span>{breakdown.length} kriter</span>
        </div>

        <div className="quality-check-grid">
          {breakdown.map((item) => (
            <div key={item.label} className="quality-check good">
              <span>{item.label === "Pozisyon uyumu" && !player.position_match ? "⚠️" : "✅"}</span>

              <div>
                <strong>
                  {item.label}: raw {item.score} / {item.max_score}
                </strong>

                <p>
                  Ağırlık: {item.weight ?? "-"} • Ağırlıklı katkı:{" "}
                  {item.weighted_score ?? "-"}
                </p>

                {item.performance_profile && (
                  <p>Performans profili: {item.performance_profile}</p>
                )}

                <p>{item.message}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="stat-grid">
        <FitStatCard
          title="Toplam Dakika"
          value={formatNumber(player.total_minutes)}
          subtitle="oynanmış dakika"
        />

        <FitStatCard
          title="Toplam Maç"
          value={formatNumber(player.total_appearances)}
          subtitle="performans verisi"
        />

        <FitStatCard
          title="Gol + Asist"
          value={formatNumber(player.goal_contributions)}
          subtitle="skor katkısı"
        />

        <FitStatCard
          title="G+A / 90"
          value={player.goal_contributions_per_90 ?? "-"}
          subtitle="90 dakika başına"
        />
      </div>
    </>
  );
}

function getVisiblePlayers(players, resultFilter, sortMode) {
  let nextPlayers = [...players];

  if (resultFilter === "match") {
    nextPlayers = nextPlayers.filter((player) => player.position_match);
  }

  if (resultFilter === "alternative") {
    nextPlayers = nextPlayers.filter((player) => !player.position_match);
  }

  nextPlayers.sort((a, b) => {
    if (sortMode === "scout-v2") {
      return toNumber(b.scout_score_v2) - toNumber(a.scout_score_v2);
    }

    if (sortMode === "youngest") {
      return toNumber(a.age, 999) - toNumber(b.age, 999);
    }

    if (sortMode === "cheapest") {
      return (
        toNumber(a.latest_market_value, 999999999999) -
        toNumber(b.latest_market_value, 999999999999)
      );
    }

    if (sortMode === "minutes") {
      return toNumber(b.total_minutes) - toNumber(a.total_minutes);
    }

    if (sortMode === "contribution") {
      return toNumber(b.goal_contributions) - toNumber(a.goal_contributions);
    }

    return toNumber(b.team_fit_score) - toNumber(a.team_fit_score);
  });

  return nextPlayers;
}

export default function TeamFitPage() {
  const [teamKeyword, setTeamKeyword] = useState("");
  const [teams, setTeams] = useState([]);
  const [selectedTeam, setSelectedTeam] = useState(null);

  const [positionNeed, setPositionNeed] = useState("kanat");
  const [playerKeyword, setPlayerKeyword] = useState("");
  const [maxMarketValue, setMaxMarketValue] = useState("50000000");
  const [preferredAgeMax, setPreferredAgeMax] = useState("26");
  const [weightProfileMode, setWeightProfileMode] = useState("auto");
  const [weightProfiles, setWeightProfiles] = useState(DEFAULT_WEIGHT_PROFILES);

  const [players, setPlayers] = useState([]);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  const [analysisMeta, setAnalysisMeta] = useState(null);

  const [profileComparison, setProfileComparison] = useState([]);
  const [profileComparisonLoading, setProfileComparisonLoading] = useState(false);
  const [profileComparisonError, setProfileComparisonError] = useState("");

  const [resultFilter, setResultFilter] = useState("all");
  const [sortMode, setSortMode] = useState("team-fit");

  const [loadingTeams, setLoadingTeams] = useState(false);
  const [loadingAnalyze, setLoadingAnalyze] = useState(false);
  const [error, setError] = useState("");

  const visiblePlayers = getVisiblePlayers(players, resultFilter, sortMode);

  useEffect(() => {
    async function loadWeightProfiles() {
      try {
        const result = await getTeamFitWeightProfiles();

        if (result.ok && Array.isArray(result.data) && result.data.length > 0) {
          setWeightProfiles(result.data);
        }
      } catch {
        setWeightProfiles(DEFAULT_WEIGHT_PROFILES);
      }
    }

    loadWeightProfiles();
  }, []);

  async function searchTeams() {
    try {
      setError("");
      setLoadingTeams(true);

      const result = await searchTeamsForTeamFit(teamKeyword, 20);

      if (!result.ok) {
        throw new Error(result.message || "Takım araması başarısız oldu.");
      }

      setTeams(result.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingTeams(false);
    }
  }

  async function runAnalysis() {
    try {
      setError("");
      setLoadingAnalyze(true);
      setSelectedPlayer(null);
      setProfileComparison([]);
      setProfileComparisonError("");
      setResultFilter("all");
      setSortMode("team-fit");

      const result = await analyzeTeamFit({
        teamName: selectedTeam?.team_name || teamKeyword || "",
        positionNeed,
        keyword: playerKeyword,
        maxMarketValue,
        preferredAgeMax,
        weightProfileMode,
        limit: 30,
      });

      if (!result.ok) {
        throw new Error(result.message || "Takım uyumu analizi başarısız oldu.");
      }

      setPlayers(result.data || []);
      setAnalysisMeta({
        count: result.count,
        team_name: result.team_name,
        position_need: result.position_need,
        position_terms: result.position_terms || [],
        weight_profile_mode: result.weight_profile_mode || weightProfileMode,
        weight_profile: result.weight_profile || null,
        keyword: result.keyword,
        max_market_value: result.max_market_value,
        preferred_age_max: result.preferred_age_max,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingAnalyze(false);
    }
  }

  async function runProfileComparison() {
    if (!selectedPlayer) {
      return;
    }

    try {
      setProfileComparisonLoading(true);
      setProfileComparisonError("");
      setProfileComparison([]);

      const activeProfiles =
        weightProfiles && weightProfiles.length > 0
          ? weightProfiles
          : DEFAULT_WEIGHT_PROFILES;

      const rows = [];

      for (const profile of activeProfiles) {
        try {
          const result = await analyzeTeamFit({
            teamName: selectedTeam?.team_name || teamKeyword || "",
            positionNeed,
            keyword: selectedPlayer.player_name || selectedPlayer.display_name || "",
            maxMarketValue,
            preferredAgeMax,
            weightProfileMode: profile.mode,
            limit: 50,
          });

          if (!result.ok) {
            rows.push({
              mode: profile.mode,
              label: profile.label,
              ok: false,
              message: result.message || "Analiz başarısız.",
            });
            continue;
          }

          const candidates = result.data || [];

          let matchedPlayer = candidates.find(
            (candidate) => String(candidate.id) === String(selectedPlayer.id)
          );

          if (!matchedPlayer) {
            matchedPlayer = candidates.find(
              (candidate) =>
                String(candidate.player_name || "").toLowerCase() ===
                String(selectedPlayer.player_name || "").toLowerCase()
            );
          }

          if (!matchedPlayer) {
            rows.push({
              mode: profile.mode,
              label: profile.label,
              ok: false,
              message: "Oyuncu bu profil analizinde bulunamadı.",
            });
            continue;
          }

          const decision = matchedPlayer.team_fit_decision || {};
          const matchedProfile = matchedPlayer.weight_profile || {};

          rows.push({
            mode: profile.mode,
            label: profile.label,
            ok: true,
            profile_name: matchedProfile.profile_name || profile.label,
            team_fit_score: matchedPlayer.team_fit_score,
            decision: decision.decision || "-",
            confidence: matchedPlayer.team_fit_confidence || "-",
            position_match: matchedPlayer.position_match,
          });
        } catch (err) {
          rows.push({
            mode: profile.mode,
            label: profile.label,
            ok: false,
            message: err.message || "Profil karşılaştırması başarısız.",
          });
        }
      }

      rows.sort((a, b) => toNumber(b.team_fit_score, -1) - toNumber(a.team_fit_score, -1));

      setProfileComparison(rows);
    } catch (err) {
      setProfileComparisonError(err.message || "Profil karşılaştırması yapılamadı.");
    } finally {
      setProfileComparisonLoading(false);
    }
  }

  function selectPosition(position) {
    setPositionNeed(position);
    setSelectedPlayer(null);
    setProfileComparison([]);
    setProfileComparisonError("");
  }

  function selectWeightProfile(mode) {
    setWeightProfileMode(mode);
    setSelectedPlayer(null);
    setProfileComparison([]);
    setProfileComparisonError("");
  }

  function handleSelectPlayer(player) {
    setSelectedPlayer(player);
    setProfileComparison([]);
    setProfileComparisonError("");
  }

  return (
    <div>
      <PageTitle
        title="Takım Uyumu Analizi"
        description="Seçilen takım, pozisyon ihtiyacı ve ağırlık profiline göre oyuncu adaylarını Team Fit skoru ile sırala."
      />

      {error && <ErrorBox message={error} />}

      <div className="report-layout">
        <div className="panel report-search-panel">
          <div className="panel-header">
            <h3>Takım ve İhtiyaç</h3>
            <span>{players.length} aday</span>
          </div>

          <div className="search-row">
            <input
              value={teamKeyword}
              onChange={(event) => setTeamKeyword(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  searchTeams();
                }
              }}
              placeholder="Takım ara: Real, Barcelona..."
            />

            <button onClick={searchTeams}>
              {loadingTeams ? "Aranıyor..." : "Takım Ara"}
            </button>
          </div>

          <div className="report-candidate-list compact">
            {teams.map((team) => (
              <TeamCard
                key={team.id}
                team={team}
                selected={selectedTeam?.id === team.id}
                onClick={() => setSelectedTeam(team)}
              />
            ))}
          </div>

          {selectedTeam && (
            <div className="note-box">
              <strong>Seçilen takım</strong>
              <p>
                {selectedTeam.team_name} • {selectedTeam.country_name || "-"}
              </p>
            </div>
          )}

          <div className="panel-header">
            <h3>Pozisyon İhtiyacı</h3>
            <span>Hızlı seçim</span>
          </div>

          <PositionQuickButtons
            selectedPosition={positionNeed}
            onSelect={selectPosition}
          />

          <div className="form-grid">
            <label>
              Pozisyon ihtiyacı
              <input
                value={positionNeed}
                onChange={(event) => setPositionNeed(event.target.value)}
                placeholder="kanat, forvet, stoper, bek..."
              />
            </label>

            <label>
              Oyuncu arama kelimesi
              <input
                value={playerKeyword}
                onChange={(event) => setPlayerKeyword(event.target.value)}
                placeholder="Boş bırakabilirsin"
              />
            </label>

            <label>
              Maksimum piyasa değeri
              <input
                value={maxMarketValue}
                onChange={(event) => setMaxMarketValue(event.target.value)}
                placeholder="50000000"
              />
            </label>

            <label>
              Maksimum yaş
              <input
                value={preferredAgeMax}
                onChange={(event) => setPreferredAgeMax(event.target.value)}
                placeholder="26"
              />
            </label>
          </div>

          <WeightProfileSelector
            profiles={weightProfiles}
            selectedMode={weightProfileMode}
            onSelect={selectWeightProfile}
          />

          <button className="wide-action-button" onClick={runAnalysis}>
            {loadingAnalyze ? "Analiz yapılıyor..." : "Takım Uyumu Analiz Et"}
          </button>

          <AnalysisMetaPanel analysisMeta={analysisMeta} />

          {players.length > 0 && (
            <ResultFilterToolbar
              resultFilter={resultFilter}
              setResultFilter={setResultFilter}
              sortMode={sortMode}
              setSortMode={setSortMode}
              totalCount={players.length}
              visibleCount={visiblePlayers.length}
            />
          )}

          <div className="report-candidate-list">
            {visiblePlayers.map((player) => (
              <PlayerFitCard
                key={player.id}
                player={player}
                selected={selectedPlayer?.id === player.id}
                onClick={() => handleSelectPlayer(player)}
              />
            ))}
          </div>

          {players.length === 0 && (
            <p className="muted">
              Henüz takım uyumu adayı yok. Takım, pozisyon ve ağırlık profili seçip analiz et.
            </p>
          )}

          {players.length > 0 && visiblePlayers.length === 0 && (
            <p className="muted">
              Bu filtreye uygun aday bulunamadı. “Tümü” filtresini seçebilirsin.
            </p>
          )}
        </div>

        <div className="report-main">
          <TopCandidatesPanel
            players={visiblePlayers}
            selectedPlayer={selectedPlayer}
            onSelectPlayer={handleSelectPlayer}
          />

          <TeamFitDetailPanel
            player={selectedPlayer}
            profileComparison={profileComparison}
            profileComparisonLoading={profileComparisonLoading}
            profileComparisonError={profileComparisonError}
            onCompareProfiles={runProfileComparison}
          />
        </div>
      </div>
    </div>
  );
}