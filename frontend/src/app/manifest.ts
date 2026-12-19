import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "ArogyaMitra – Your Intelligent Health Companion",
    short_name: "ArogyaMitra",
    description:
      "AI-powered healthcare companion helping you understand your health, medical reports, and health-related questions in English and Telugu.",
    start_url: "/",
    display: "standalone",
    background_color: "#f7faf9",
    theme_color: "#0d9488",
    icons: [
      {
        src: "/icon.svg",
        sizes: "any",
        type: "image/svg+xml",
        purpose: "any",
      },
    ],
  };
}
