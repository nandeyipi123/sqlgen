/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 是否启用开发 mock（仅开发环境且值为 'true' 时生效，生产构建不含 mock） */
  readonly VITE_USE_MOCK?: string
}
