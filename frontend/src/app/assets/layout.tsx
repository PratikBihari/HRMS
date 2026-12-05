import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Asset Management", "Track IT hardware, software licenses, employee allocations, and returns.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
