/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  // No page uses next/image. This closes the /_next/image endpoint, which has open advisories in Next 14.
  images: { unoptimized: true },
};

export default nextConfig;
