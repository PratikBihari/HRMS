import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Employee Management", "Manage employee directory, lifecycle, encrypted statutory PII, and Excel import/export.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
