import 'server-only'

import { cookies, headers } from 'next/headers'
import Negotiator from 'negotiator'
import { match } from '@formatjs/intl-localematcher'
import type { Locale } from '.'
import { i18n } from '.'

const normalizeLocales = (values: string[]): string[] => {
  return values.filter(Boolean).flatMap((value) => {
    try {
      return Intl.getCanonicalLocales(value)
    }
    catch {
      return []
    }
  })
}

export const getLocaleOnServer = async (): Promise<Locale> => {
  // @ts-expect-error locales are readonly
  const locales = normalizeLocales([...i18n.locales])

  let languages: string[] | undefined
  // get locale from cookie
  const localeCookie = (await cookies()).get('locale')
  languages = localeCookie?.value ? [localeCookie.value] : []

  if (!languages.length) {
    // Negotiator expects plain object so we need to transform headers
    const negotiatorHeaders: Record<string, string> = {}
    const headersList = await headers()
    headersList.forEach((value, key) => (negotiatorHeaders[key] = value))
    // Use negotiator and intl-localematcher to get best locale
    languages = new Negotiator({ headers: negotiatorHeaders }).languages()
  }

  // match locale
  const normalizedLanguages = normalizeLocales(languages || [])
  const fallbackLocale = locales.includes(i18n.defaultLocale) ? i18n.defaultLocale : locales[0]
  const matchedLocale = match(normalizedLanguages, locales, fallbackLocale) as Locale
  return matchedLocale
}
