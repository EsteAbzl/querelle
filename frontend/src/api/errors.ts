import { ApiError } from './client'

/** French message for an error thrown by request() or a store action. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return 'Une erreur inattendue est survenue.'
  if (error.status === 0) return 'Serveur injoignable : vérifiez votre connexion.'
  if (error.status === 401) return 'Session expirée : reconnectez-vous.'
  if (error.status >= 500) return 'Service indisponible, réessayez dans un instant.'
  // 4xx: the chat service writes its `detail` in French.
  return error.message
}
