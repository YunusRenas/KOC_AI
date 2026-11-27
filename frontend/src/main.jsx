import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";

import { OturumSaglayici } from "./auth/Oturum.jsx";
import { router } from "./router.jsx";
import "./i18n";
import "./styles/app.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000, // veri günde birkaç kez değişiyor; 5 dk taze sayılır
      retry: (sayac, hata) => hata?.status !== 404 && sayac < 2,
      refetchOnWindowFocus: false,
    },
  },
});

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <OturumSaglayici>
        <RouterProvider router={router} />
      </OturumSaglayici>
    </QueryClientProvider>
  </StrictMode>,
);
