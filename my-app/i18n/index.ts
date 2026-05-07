export const i18n = {
  defaultLocale: 'en',
  locales: ['en', 'es', 'zh', 'ja', 'fr', 'vi'],
} as const

export type Locale = typeof i18n['locales'][number]
