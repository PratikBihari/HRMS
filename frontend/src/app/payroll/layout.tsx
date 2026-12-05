import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Payroll Management", "Indian payroll processing (PF, ESI, PT, TDS, Gratuity), bank statements, and PDF payslips.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
