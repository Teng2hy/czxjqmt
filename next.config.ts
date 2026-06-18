import type { NextConfig } from 'next';

const API_PORT = process.env.API_PORT || '8000';
const API_BASE = `http://localhost:${API_PORT}`;

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${API_BASE}/api/:path*`,
      },
      {
        source: '/health',
        destination: `${API_BASE}/health`,
      },
    ];
  },
  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '*',
        pathname: '/**',
      },
    ],
  },
};

export default nextConfig;
