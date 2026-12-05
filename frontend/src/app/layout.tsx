import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AppProviders } from "@/lib/auth-context";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#4f46e5" },
    { media: "(prefers-color-scheme: dark)", color: "#090d16" },
  ],
};

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: "YDM HRMS — Enterprise Human Resource Management System",
    template: "%s | YDM HRMS",
  },
  description:
    "Multi-tenant enterprise HRMS for India by YDM – Your Digital Manager. Manage employee lifecycle, geo-verified attendance, leave approvals, configurable INR payroll (PF, ESI, PT, TDS, Gratuity), ATS recruitment, OKRs, and DPDP Act 2023 compliance.",
  applicationName: "YDM HRMS",
  authors: [{ name: "YDM – Your Digital Manager" }],
  creator: "YDM – Your Digital Manager",
  publisher: "YDM – Your Digital Manager",
  category: "Business & Enterprise HR Software",
  keywords: [
    "YDM HRMS",
    "Enterprise HRMS",
    "India Payroll Software",
    "Human Resource Management System",
    "Employee Self Service Portal",
    "Applicant Tracking System",
    "PF ESI PT TDS Payroll",
    "Attendance and Leave Management",
    "Multi-tenant SaaS HRMS",
    "DPDP Act 2023 Compliance",
  ],
  alternates: {
    canonical: "/",
  },
  openGraph: {
    type: "website",
    locale: "en_IN",
    url: "/",
    siteName: "YDM HRMS",
    title: "YDM HRMS — Enterprise Human Resource Management System",
    description:
      "Modern multi-tenant Indian HRMS & Payroll platform with RBAC, ATS, Attendance, Leave, Performance OKRs, and ESS/MSS portals.",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "YDM HRMS — Your Digital Manager Enterprise SaaS",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "YDM HRMS — Enterprise Human Resource Management System",
    description:
      "Modern multi-tenant Indian HRMS & Payroll platform with RBAC, ATS, Attendance, Leave, Performance OKRs, and ESS/MSS portals.",
    images: ["/og-image.png"],
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      "max-image-preview": "large",
      "max-snippet": -1,
      "max-video-preview": -1,
    },
  },
  icons: {
    icon: [
      { url: "/icon.svg", type: "image/svg+xml" },
      { url: "/favicon.ico", sizes: "any" },
      { url: "/icon-192.png", type: "image/png", sizes: "192x192" },
    ],
    apple: [{ url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
    shortcut: ["/favicon.ico"],
  },
  manifest: "/manifest.webmanifest",
};

const structuredData = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: "YDM HRMS",
  applicationCategory: "BusinessApplication",
  operatingSystem: "Web",
  description:
    "Multi-tenant enterprise Human Resource Management System for India supporting INR payroll (PF, ESI, PT, TDS, Gratuity), attendance, leave, shifts, ATS recruitment, and ESS/MSS.",
  publisher: {
    "@type": "Organization",
    name: "YDM – Your Digital Manager",
  },
  offers: {
    "@type": "Offer",
    priceCurrency: "INR",
    price: "199",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN" suppressHydrationWarning>
      <body className="font-sans antialiased">
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(structuredData) }}
        />
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
