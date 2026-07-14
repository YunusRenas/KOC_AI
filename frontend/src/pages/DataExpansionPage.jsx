import { useEffect, useState } from "react";

import {
  getDataExpansionSummary,
  runDataExpansionProfile,
  runCustomDataExpansion,
} from "../services/unifiedDataExpansionApi.js";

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

function LoadingBox({ message = "Yükleniyor..." }) {
  return <div className="panel">{message}</div>;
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

function formatDate(value) {
  if (!value) {
    return "-";
  }

  try {
    return new Date(value).toLocaleString("tr-TR");
  } catch {
    return String(value);
  }
}

function StatCard({ title, value, subtitle }) {
  return (
    <div className="stat-card">
      <p>{title}</p>
      <h3>{formatNumber(value)}</h3>
      <span>{subtitle}</span>
    </div>
  );
}

function ProfileCard({ profileName, profile, onRun, running }) {
  return (
    <div className="profile-card">
      <div>
        <h3>{profileName.toUpperCase()}</h3>
        <p>{profile.description}</p>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Core limit</p>
          <h3>{formatNumber(profile.core_limit)}</h3>
        </div>

        <div className="mini-card">
          <p>Appearances limit</p>
          <h3>{formatNumber(profile.appearances_limit)}</h3>
        </div>
      </div>

      <button onClick={() => onRun(profileName)} disabled={running}>
        {running ? "Çalışıyor..." : `${profileName} Çalıştır`}
      </button>
    </div>
  );
}

function TableCountsPanel({ tableCounts }) {
  const rows = Object.entries(tableCounts || {});

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Unified Tablo Sayıları</h3>
        <span>{rows.length} tablo</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Tablo</th>
            <th>Kayıt Sayısı</th>
          </tr>
        </thead>

        <tbody>
          {rows.map(([tableName, count]) => (
            <tr key={tableName}>
              <td>
                <strong>{tableName}</strong>
              </td>
              <td>{formatNumber(count)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && <p className="muted">Tablo sayısı bulunamadı.</p>}
    </div>
  );
}

function SourceMappingPanel({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Kaynak Mapping Sayıları</h3>
        <span>{rows.length} kayıt</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Kaynak</th>
            <th>Entity</th>
            <th>Sayı</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item, index) => (
            <tr key={`${item.source_code}-${item.entity_type}-${index}`}>
              <td>{item.source_code || "-"}</td>
              <td>{item.entity_type || "-"}</td>
              <td>{formatNumber(item.count)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && <p className="muted">Mapping kaydı bulunamadı.</p>}
    </div>
  );
}

function TopPerformancePanel({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>En İyi Performans Örnekleri</h3>
        <span>{rows.length} oyuncu</span>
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
            <th>G+A</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item, index) => (
            <tr key={`${item.player_name}-${item.season}-${index}`}>
              <td>
                <strong>{item.player_name || "-"}</strong>
              </td>
              <td>{item.team_name || "-"}</td>
              <td>{item.competition_name || "-"}</td>
              <td>{item.season || "-"}</td>
              <td>{formatNumber(item.appearances)}</td>
              <td>{formatNumber(item.minutes_played)}</td>
              <td>{formatNumber(item.goals)}</td>
              <td>{formatNumber(item.assists)}</td>
              <td>{formatNumber(item.goal_contributions)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && <p className="muted">Performans örneği bulunamadı.</p>}
    </div>
  );
}

function ImportLogsPanel({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Son Import Logları</h3>
        <span>{rows.length} kayıt</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Dosya</th>
            <th>Tip</th>
            <th>Durum</th>
            <th>Import</th>
            <th>Skipped</th>
            <th>Tarih</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item) => (
            <tr key={item.id}>
              <td>{item.id}</td>
              <td>{item.source_file || "-"}</td>
              <td>{item.import_type || "-"}</td>
              <td>{item.status || "-"}</td>
              <td>{formatNumber(item.imported_rows)}</td>
              <td>{formatNumber(item.skipped_rows)}</td>
              <td>{formatDate(item.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && <p className="muted">Import logu bulunamadı.</p>}
    </div>
  );
}

function RunResultPanel({ result }) {
  if (!result) {
    return null;
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Son Veri Genişletme Sonucu</h3>
        <span>{result.ok ? "Başarılı" : "Başarısız"}</span>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Profil</p>
          <h3>{result.profile || "custom"}</h3>
        </div>

        <div className="mini-card">
          <p>Core limit</p>
          <h3>{formatNumber(result.core_limit)}</h3>
        </div>

        <div className="mini-card">
          <p>Appearances limit</p>
          <h3>{formatNumber(result.appearances_limit)}</h3>
        </div>

        <div className="mini-card">
          <p>Süre</p>
          <h3>{result.duration_seconds ?? 0} sn</h3>
        </div>
      </div>

      <div className="note-box">
        <strong>Mesaj</strong>
        <p>{result.message}</p>
      </div>

      <div className="note-box">
        <strong>Core Result</strong>
        <p>{JSON.stringify(result.core_result)}</p>
      </div>

      <div className="note-box">
        <strong>Appearances Result</strong>
        <p>{JSON.stringify(result.appearances_result)}</p>
      </div>
    </div>
  );
}

export default function DataExpansionPage() {
  const [summary, setSummary] = useState(null);
  const [runResult, setRunResult] = useState(null);
  const [coreLimit, setCoreLimit] = useState("10000");
  const [appearancesLimit, setAppearancesLimit] = useState("50000");
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  async function loadSummary() {
    try {
      setError("");
      setLoading(true);

      const result = await getDataExpansionSummary();

      if (!result.ok) {
        throw new Error(result.message || "Veri genişletme özeti alınamadı.");
      }

      setSummary(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runProfile(profileName) {
    try {
      setError("");

      const confirmed = window.confirm(
        `${profileName} veri genişletme çalıştırılsın mı? Bu işlem biraz sürebilir.`
      );

      if (!confirmed) {
        return;
      }

      setRunning(true);

      const result = await runDataExpansionProfile(profileName);

      setRunResult(result);

      if (!result.ok) {
        throw new Error(result.message || "Veri genişletme işlemi başarısız oldu.");
      }

      await loadSummary();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  async function runCustom() {
    try {
      setError("");

      const coreLimitNumber = Number(coreLimit);
      const appearancesLimitNumber = Number(appearancesLimit);

      if (
        Number.isNaN(coreLimitNumber)
        || coreLimitNumber <= 0
        || Number.isNaN(appearancesLimitNumber)
        || appearancesLimitNumber <= 0
      ) {
        throw new Error("Core limit ve appearances limit geçerli sayı olmalı.");
      }

      const confirmed = window.confirm(
        `Custom import çalıştırılsın mı?\nCore: ${coreLimitNumber}\nAppearances: ${appearancesLimitNumber}`
      );

      if (!confirmed) {
        return;
      }

      setRunning(true);

      const result = await runCustomDataExpansion(
        coreLimitNumber,
        appearancesLimitNumber
      );

      setRunResult(result);

      if (!result.ok) {
        throw new Error(result.message || "Custom veri genişletme başarısız oldu.");
      }

      await loadSummary();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  useEffect(() => {
    loadSummary();
  }, []);

  const profiles = summary?.profiles || {};
  const performanceSummary = summary?.performance_summary || {};

  return (
    <div>
      <PageTitle
        title="Veri Genişletme"
        description="Transfermarkt verisini büyüt, import durumunu izle ve unified veri kapsamını kontrol et."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}
      {running && (
        <LoadingBox message="Veri genişletme çalışıyor. Bu işlem biraz sürebilir, sayfayı kapatma." />
      )}

      <div className="stat-grid">
        <StatCard
          title="Oyuncu"
          value={summary?.table_counts?.unified_players}
          subtitle="unified_players"
        />

        <StatCard
          title="Takım"
          value={summary?.table_counts?.unified_teams}
          subtitle="unified_teams"
        />

        <StatCard
          title="Performans Satırı"
          value={performanceSummary.stat_rows}
          subtitle="season stats"
        />

        <StatCard
          title="Stats Oyuncusu"
          value={performanceSummary.players_with_stats}
          subtitle="performans verili"
        />
      </div>

      <div className="stat-grid">
        <StatCard
          title="Toplam Maç Görünümü"
          value={performanceSummary.total_appearances}
          subtitle="appearances toplam"
        />

        <StatCard
          title="Toplam Dakika"
          value={performanceSummary.total_minutes}
          subtitle="oynanmış dakika"
        />

        <StatCard
          title="Toplam Gol"
          value={performanceSummary.total_goals}
          subtitle="performans verisi"
        />

        <StatCard
          title="Toplam Asist"
          value={performanceSummary.total_assists}
          subtitle="performans verisi"
        />
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Hazır Veri Genişletme Profilleri</h3>
          <span>Pilot / Medium / Large</span>
        </div>

        <div className="profile-grid">
          {Object.entries(profiles).map(([profileName, profile]) => (
            <ProfileCard
              key={profileName}
              profileName={profileName}
              profile={profile}
              onRun={runProfile}
              running={running}
            />
          ))}
        </div>

        {Object.keys(profiles).length === 0 && (
          <p className="muted">Profil bilgisi bulunamadı.</p>
        )}
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3>Özel Veri Genişletme</h3>
          <span>Limitleri sen belirle</span>
        </div>

        <div className="search-row">
          <input
            value={coreLimit}
            onChange={(event) => setCoreLimit(event.target.value)}
            placeholder="Core limit: 10000"
          />

          <input
            value={appearancesLimit}
            onChange={(event) => setAppearancesLimit(event.target.value)}
            placeholder="Appearances limit: 50000"
          />

          <button onClick={runCustom} disabled={running}>
            {running ? "Çalışıyor..." : "Custom Import Çalıştır"}
          </button>

          <button onClick={loadSummary} disabled={running}>
            Özeti Yenile
          </button>
        </div>

        <div className="note-box">
          <strong>Öneri</strong>
          <p>
            Önce pilot, sonra medium çalıştır. Large import daha uzun sürebilir.
            Full importu şimdilik frontend üzerinden çalıştırmıyoruz.
          </p>
        </div>
      </div>

      <RunResultPanel result={runResult} />

      <div className="expansion-grid">
        <TableCountsPanel tableCounts={summary?.table_counts || {}} />
        <SourceMappingPanel rows={summary?.source_mapping_counts || []} />
      </div>

      <TopPerformancePanel rows={summary?.top_performance_samples || []} />
      <ImportLogsPanel rows={summary?.latest_import_logs || []} />
    </div>
  );
}