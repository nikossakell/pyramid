/**
 * Φύλακας των διαδρομών /admin/* (φορτώνεται μόνο όταν ζητηθεί η κονσόλα). Χωρίς συνεδρία κονσόλας → S02 (ίδια
 * οθόνη εισόδου). Ρόλοι: oncall = ειδοποιήσεις + κατάσταση συστήματος· pi = όλα. Ο server ελέγχει ξανά κάθε αίτημα.
 */
import type { Role } from './copy'
import { useConsoleSession } from './session'

export const ROUTE_ROLES: Record<string, Role[]> = {
  'console-alerts': ['pi', 'oncall'],
  'console-alert': ['pi', 'oncall'],
  'console-system': ['pi', 'oncall'],
  'console-suspensions': ['pi'],
  'console-withdrawals': ['pi'],
}

export type ConsoleGuardResult = true | { name: 'login' } | { name: 'console-alerts' }

export function consoleGuard(to: { name?: string | symbol | null }, session: { active: boolean; role: Role | null }): ConsoleGuardResult {
  if (!session.active || session.role === null) return { name: 'login' }
  const roles = ROUTE_ROLES[String(to.name ?? '')]
  if (!roles) return { name: 'console-alerts' }
  return roles.includes(session.role) ? true : { name: 'console-alerts' }
}

export const canSee = (name: string, role: Role | null): boolean => role !== null && (ROUTE_ROLES[name] ?? []).includes(role)

export function enterConsole(to: { name?: string | symbol | null }): ConsoleGuardResult {
  return consoleGuard(to, useConsoleSession())
}
