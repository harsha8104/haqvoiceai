export default {
  agentRules: false,
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${process.env.HAQVOICE_BACKEND || "http://127.0.0.1:8000"}/api/:path*` }];
  },
};
