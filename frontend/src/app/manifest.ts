import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "YDM HRMS — Enterprise Human Resource Management System",
    short_name: "YDM HRMS",
    description:
      "Multi-tenant enterprise HRMS & Indian payroll platform by YDM – Your Digital Manager.",
    start_url: "/dashboard",
    display: "standalone",
    background_color: "#090d16",
    theme_color: "#4f46e5",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
