import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Reports & Analytics", "Headcount, attendance, and payroll analytics with Excel, CSV, and print exports.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
