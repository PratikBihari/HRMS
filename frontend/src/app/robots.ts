import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/login", "/careers/"],
        disallow: [
          "/api/",
          "/dashboard",
          "/employees",
          "/attendance",
          "/leave",
          "/shifts",
          "/payroll",
          "/performance",
          "/expenses",
          "/assets",
          "/documents",
          "/training",
          "/reports",
          "/announcements",
          "/helpdesk",
          "/calendar",
          "/settings",
          "/ess",
        ],
      },
    ],
    sitemap: `${siteUrl}/sitemap.xml`,
  };
}
