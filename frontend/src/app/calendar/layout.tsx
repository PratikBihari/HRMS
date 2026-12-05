import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("HR Calendar", "Holidays, birthdays, work anniversaries, leaves, interviews, and payroll dates.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
