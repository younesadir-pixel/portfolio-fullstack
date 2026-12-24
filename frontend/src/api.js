/**
 * Utility for resolving backend API endpoints dynamically.
 * In development, relative /api/* paths proxy to the local Django backend via Vite.
 * In production, uses VITE_API_URL if configured, or same-origin Vercel Serverless /api/* routes.
 */
const API_BASE_URL = (import.meta.env.VITE_API_URL || '').trim();

export const getApiUrl = (endpoint) => {
  if (!API_BASE_URL) return endpoint;
  const base = API_BASE_URL.replace(/\/$/, '');
  const path = endpoint.replace(/^\//, '');
  return `${base}/${path}`;
};

