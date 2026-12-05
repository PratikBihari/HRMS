import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Attendance Management", "Daily check-in/out, GPS attendance, breaks, overtime, and correction approvals.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
