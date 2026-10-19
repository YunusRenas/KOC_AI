import { useTranslation } from "react-i18next";
import { Link } from "react-router";

export default function NotFoundPage() {
  const { t } = useTranslation();

  return (
    <div className="max-w-md">
      <h1 className="font-display text-3xl font-bold">{t("notFound.title")}</h1>
      <p className="mt-2 text-muted">{t("notFound.text")}</p>
      <Link to="/oyuncular" className="mt-6 inline-block text-accent underline-offset-4 hover:underline">
        {t("notFound.link")}
      </Link>
    </div>
  );
}
