import { useEffect, useState } from "react";

import {
  getFullDataQualityReport,
  repairBirthDates,
} from "../services/unifiedDataQualityApi.js";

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

function StatCard({ title, value, subtitle }) {
  return (
    <div className="stat-card">
      <p>{title}</p>
      <h3>{formatNumber(value)}</h3>
      <span>{subtitle}</span>
    </div>
  );
}

function calculatePercentage(part, total) {
  const partNumber = Number(part || 0);
  const totalNumber = Number(total || 0);

  if (totalNumber === 0) {
    return 0;
  }

  return Math.round((partNumber / totalNumber) * 100);
}

function QualityProgress({ title, current, total }) {
  const percentage = calculatePercentage(current, total);

  return (
    <div className="quality-progress">
      <div className="quality-progress-header">
        <strong>{title}</strong>
        <span>{percentage}%</span>
      </div>

      <div className="quality-progress-bar">
        <div
          className="quality-progress-fill"
          style={{ width: `${percentage}%` }}
        />
      </div>

      <p>
        {formatNumber(current)} / {formatNumber(total)}
      </p>
    </div>
  );
}

function AgeDistributionTable({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Yaş Dağılımı</h3>
        <span>{rows.length} grup</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Yaş Grubu</th>
            <th>Oyuncu Sayısı</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item) => (
            <tr key={item.age_group}>
              <td>
                <strong>{item.age_group}</strong>
              </td>
              <td>{formatNumber(item.player_count)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && (
        <p className="muted">Yaş dağılımı bulunamadı.</p>
      )}
    </div>
  );
}

function ProblemBirthDateTable({ rows }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Problemli Doğum Tarihi Örnekleri</h3>
        <span>{rows.length} örnek</span>
      </div>

      <table>
        <thead>
          <tr>
            <th>Oyuncu ID</th>
            <th>Oyuncu</th>
            <th>Doğum Tarihi</th>
          </tr>
        </thead>

        <tbody>
          {rows.map((item) => (
            <tr key={item.player_id}>
              <td>{item.player_id}</td>
              <td>
                <strong>{item.player_name}</strong>
              </td>
              <td>{item.date_of_birth || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 && (
        <p className="muted">Problemli doğum tarihi örneği bulunamadı.</p>
      )}
    </div>
  );
}

function RepairResultBox({ result }) {
  if (!result) {
    return null;
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Son Düzeltme Sonucu</h3>
        <span>{result.ok ? "Başarılı" : "Başarısız"}</span>
      </div>

      <div className="mini-grid">
        <div className="mini-card">
          <p>Kontrol Edilen</p>
          <h3>{formatNumber(result.checked)}</h3>
        </div>

        <div className="mini-card">
          <p>Güncellenen</p>
          <h3>{formatNumber(result.updated)}</h3>
        </div>

        <div className="mini-card">
          <p>Atlanan</p>
          <h3>{formatNumber(result.skipped)}</h3>
        </div>

        <div className="mini-card">
          <p>Kaynak</p>
          <h3>{result.source_code || "-"}</h3>
        </div>
      </div>

      <div className="note-box">
        <strong>Mesaj</strong>
        <p>{result.message}</p>
      </div>

      {result.sample_updates && result.sample_updates.length > 0 && (
        <div className="note-box">
          <strong>Örnek Güncellemeler</strong>
          {result.sample_updates.map((item) => (
            <p key={item.player_id}>
              • {item.player_name}: {item.old_date_of_birth || "-"} →{" "}
              {item.new_date_of_birth}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

export default function DataQualityPage() {
  const [report, setReport] = useState(null);
  const [repairLimit, setRepairLimit] = useState("1000");
  const [repairResult, setRepairResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [repairLoading, setRepairLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadReport() {
    try {
      setError("");
      setLoading(true);

      const result = await getFullDataQualityReport();

      if (!result.ok) {
        throw new Error(result.message || "Veri kalite raporu alınamadı.");
      }

      setReport(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runRepair() {
    try {
      setError("");
      setRepairLoading(true);

      const limitNumber = Number(repairLimit || 1000);

      if (Number.isNaN(limitNumber) || limitNumber <= 0) {
        throw new Error("Düzeltme limiti geçerli bir sayı olmalı.");
      }

      const result = await repairBirthDates(
        "TRANSFERMARKT_KAGGLE",
        limitNumber
      );

      setRepairResult(result);

      if (!result.ok) {
        throw new Error(result.message || "Doğum tarihi düzeltme işlemi başarısız.");
      }

      await loadReport();
    } catch (err) {
      setError(err.message);
    } finally {
      setRepairLoading(false);
    }
  }

  useEffect(() => {
    loadReport();
  }, []);

  const birthDateReport = report?.birth_date_report || {};
  const ageCoverageReport = report?.age_coverage_report || {};

  const totalPlayers = birthDateReport.total_players || ageCoverageReport.total_players || 0;

  return (
    <div>
      <PageTitle
        title="Veri Kalitesi"
        description="Oyuncu doğum tarihi, yaş kapsamı ve veri temizliği durumunu kontrol et."
      />

      {error && <ErrorBox message={error} />}
      {loading && <LoadingBox />}

      <div className="stat-grid">
        <StatCard
          title="Toplam Oyuncu"
          value={totalPlayers}
          subtitle="unified_players"
        />

        <StatCard
          title="Geçerli Doğum Tarihi"
          value={birthDateReport.valid_birth_date}
          subtitle="yaş hesaplanabilir"
        />

        <StatCard
          title="Eksik Doğum Tarihi"
          value={birthDateReport.missing_birth_date}
          subtitle="temizlenmesi gereken"
        />

        <StatCard
          title="Yaşı Bilinen"
          value={ageCoverageReport.players_with_age}
          subtitle="analizde kullanılabilir"
        />
      </div>

      <div className="quality-grid">
        <div className="panel">
          <div className="panel-header">
            <h3>Kalite Oranları</h3>
            <span>Doğum tarihi / yaş</span>
          </div>

          <QualityProgress
            title="Geçerli doğum tarihi oranı"
            current={birthDateReport.valid_birth_date}
            total={totalPlayers}
          />

          <QualityProgress
            title="Yaşı hesaplanan oyuncu oranı"
            current={ageCoverageReport.players_with_age}
            total={totalPlayers}
          />

          <div className="note-box">
            <strong>Yaş aralığı</strong>
            <p>
              Minimum yaş: {ageCoverageReport.min_age ?? "-"} • Maksimum yaş:{" "}
              {ageCoverageReport.max_age ?? "-"}
            </p>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3>Doğum Tarihi Düzeltme</h3>
            <span>Transfermarkt mapping</span>
          </div>

          <div className="search-row">
            <input
              value={repairLimit}
              onChange={(event) => setRepairLimit(event.target.value)}
              placeholder="Limit: 1000"
            />

            <button onClick={runRepair}>
              {repairLoading ? "Düzeltiliyor..." : "Düzeltmeyi Çalıştır"}
            </button>

            <button onClick={loadReport}>Raporu Yenile</button>
          </div>

          <div className="note-box">
            <strong>Not</strong>
            <p>
              Bu işlem oyuncuların kaynak mapping verilerini kontrol eder.
              Raw data içinde daha düzgün doğum tarihi varsa unified_players
              tablosunu günceller.
            </p>
          </div>
        </div>
      </div>

      <RepairResultBox result={repairResult} />

      <div className="quality-grid">
        <AgeDistributionTable
          rows={ageCoverageReport.age_distribution || []}
        />

        <ProblemBirthDateTable
          rows={birthDateReport.sample_problem_rows || []}
        />
      </div>
    </div>
  );
}