import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Announcements", "Company and department announcements with read acknowledgement tracking.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
