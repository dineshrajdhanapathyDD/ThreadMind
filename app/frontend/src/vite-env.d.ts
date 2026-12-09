/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API Gateway origin for production builds, e.g. https://abc.execute-api.us-east-1.amazonaws.com. Empty in dev. */
  readonly VITE_API_BASE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
