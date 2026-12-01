/** Which install this binary is. Set at EAS build time; local dev stays aqua. */
export type AppVariant = 'aqua' | 'cpa';

export function appVariant(raw: string | undefined = process.env.EXPO_PUBLIC_APP_VARIANT): AppVariant {
  return raw === 'cpa' ? 'cpa' : 'aqua';
}

/** Home-screen / login title. Aqua keeps the translated attendance name. */
export function appDisplayName(variant: AppVariant): string | null {
  return variant === 'cpa' ? 'AQUA ERP' : null;
}

function hostnameOf(apiUrl: string): string {
  try {
    return new URL(apiUrl).hostname.toLowerCase();
  } catch {
    return apiUrl.toLowerCase();
  }
}

/** Local and LAN builds stay Development even when the variant is set. */
function isLocalHost(hostname: string): boolean {
  if (hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '10.0.2.2') return true;
  if (hostname.startsWith('192.168.') || hostname.startsWith('10.')) return true;
  const parts = hostname.split('.').map(part => Number(part));
  return parts.length === 4 && parts[0] === 172 && parts[1] >= 16 && parts[1] <= 31;
}

/**
 * Label shown under App information.
 * Known hosts win over the build variant so a mismatched API URL is visible.
 */
export function deploymentLabel(apiUrl: string, variant: AppVariant = 'aqua'): string {
  const hostname = hostnameOf(apiUrl);
  if (isLocalHost(hostname)) return 'Development';
  if (hostname === '35.73.36.116') return 'CPA';
  if (hostname === '57.180.114.85') return '補習社';
  if (hostname === '3.114.114.143') return 'UAT';
  if (variant === 'cpa') return 'CPA';
  return '補習社';
}
