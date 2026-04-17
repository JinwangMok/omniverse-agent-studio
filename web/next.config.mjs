/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  experimental: {
    serverExternalPackages: [],
  },
  env: {
    NEXT_PUBLIC_AGENT_URL: process.env.NEXT_PUBLIC_AGENT_URL ?? 'http://localhost:8080',
    NEXT_PUBLIC_ISAAC_HOST: process.env.NEXT_PUBLIC_ISAAC_HOST ?? 'localhost',
    NEXT_PUBLIC_ISAAC_SIGNAL_PORT: process.env.NEXT_PUBLIC_ISAAC_SIGNAL_PORT ?? '49100',
    NEXT_PUBLIC_ISAAC_MEDIA_PORT: process.env.NEXT_PUBLIC_ISAAC_MEDIA_PORT ?? '47998',
  },
};

export default nextConfig;
