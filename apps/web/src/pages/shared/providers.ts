import { de } from "../../texts/de";

/** Display name of a provider config name; unknown names are shown as received (a-z, 0-9, "-"). */
export function providerName(name: string): string {
  return Object.prototype.hasOwnProperty.call(de.providers.names, name)
    ? de.providers.names[name as keyof typeof de.providers.names]
    : name;
}

export function providerStatusLabel(status: string): string {
  return Object.prototype.hasOwnProperty.call(de.providers.status, status)
    ? de.providers.status[status as keyof typeof de.providers.status]
    : status;
}
