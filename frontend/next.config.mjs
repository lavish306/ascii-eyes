const repo=process.env.NEXT_PUBLIC_REPO;
if(repo && !/^https:\/\/github\.com\/[a-zA-Z0-9-]+\/(?!\.{1,2}\/?$)[a-zA-Z0-9._-]+\/?$/.test(repo)){
  throw new Error("NEXT_PUBLIC_REPO must be a public HTTPS GitHub repository URL without credentials or query parameters.");
}

export default {
  output: "export",
  trailingSlash: true,
  devIndicators: false,
  poweredByHeader: false,
  experimental: { cpus: 2 },
};
