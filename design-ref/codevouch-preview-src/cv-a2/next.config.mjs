/** @type {import('next').NextConfig} */
const isExport = process.env.PREVIEW_EXPORT === '1';
const nextConfig = {
  reactStrictMode: true,
  ...(isExport ? { output: 'export', images: { unoptimized: true } } : {}),
};
export default nextConfig;
