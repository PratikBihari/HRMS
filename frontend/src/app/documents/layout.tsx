import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Document Management", "Versioned employee documents, offer letters, company policies, and expiry alerts.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
