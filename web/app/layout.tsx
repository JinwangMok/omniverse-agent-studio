import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Omniverse Agent Studio',
  description: 'Web-based Agentic AI editor for Isaac Sim with OpenUSD + Blender round-tripping',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
