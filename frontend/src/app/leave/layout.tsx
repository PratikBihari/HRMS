import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Leave Management", "Leave balances, accruals, holiday calculations, and multi-level leave approvals.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
