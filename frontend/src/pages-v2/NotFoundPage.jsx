import { Link } from "react-router";

export default function NotFoundPage() {
  return (
    <div className="max-w-md">
      <h1 className="font-display text-3xl font-bold">Bu sayfa yok</h1>
      <p className="mt-2 text-muted">Adres yanlış yazılmış ya da sayfa taşınmış olabilir.</p>
      <Link to="/oyuncular" className="mt-6 inline-block text-accent underline-offset-4 hover:underline">
        Oyuncu aramaya git
      </Link>
    </div>
  );
}
