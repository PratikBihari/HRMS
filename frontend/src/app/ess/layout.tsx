import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Self-Service Portal (ESS/MSS)", "Employee and manager self-service for profile, tax regime, payslips, assets, and MFA.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
