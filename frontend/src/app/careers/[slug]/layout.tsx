import type { Metadata } from "next";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const apiBase = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
  let companyName = slug.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  try {
    const res = await fetch(`${apiBase}/api/v1/recruitment/careers/${slug}`, {
      next: { revalidate: 60 },
    });
    if (res.ok) {
      const data = await res.json();
      if (data?.company_name) companyName = data.company_name;
    }
  } catch {
    // Fallback to formatted slug during offline build or network timeout
  }

  const title = `Careers at ${companyName}`;
  const description = `Explore open positions and apply online to join ${companyName} on the YDM HRMS Careers Portal.`;

  return {
    title,
    description,
    alternates: { canonical: `/careers/${slug}` },
    openGraph: {
      title: `${title} | YDM HRMS`,
      description,
      type: "website",
      url: `/careers/${slug}`,
      images: ["/og-image.png"],
    },
    twitter: {
      card: "summary_large_image",
      title: `${title} | YDM HRMS`,
      description,
      images: ["/og-image.png"],
    },
  };
}

export default function CareersLayout({ children }: { children: React.ReactNode }) {
  return children;
}
