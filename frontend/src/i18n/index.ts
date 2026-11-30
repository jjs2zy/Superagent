import { createContext, useContext } from "react";
import en from "./en";
import zh from "./zh";

export type Locale = "en" | "zh";
export type TranslationKey = keyof typeof en;

const translations: Record<Locale, Record<string, string>> = { en, zh };

export function getTranslation(locale: Locale) {
  const dict = translations[locale];
  return function t(key: TranslationKey, fallback?: string): string {
    return dict[key] ?? fallback ?? key;
  };
}

export type TFunction = ReturnType<typeof getTranslation>;

export interface LocaleContextValue {
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: TFunction;
}

export const LocaleContext = createContext<LocaleContextValue>({
  locale: "zh",
  setLocale: () => {},
  t: getTranslation("zh"),
});

export function useLocale() {
  return useContext(LocaleContext);
}

export function detectLocale(): Locale {
  const saved = localStorage.getItem("finance_monitor_locale");
  if (saved === "en" || saved === "zh") return saved;
  const lang = navigator.language.toLowerCase();
  return lang.startsWith("zh") ? "zh" : "en";
}
