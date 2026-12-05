import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("System Settings & RBAC", "Organization structure, roles, permission matrix, workflows, and security audit logs.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
