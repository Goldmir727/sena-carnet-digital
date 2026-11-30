import { useMutation, useQuery } from '@tanstack/react-query';
import api from './client';
import API_BASE from './base';
import { getAccessToken } from '../utils/session';
import { useAuth } from '../hooks/useAuth';

export function useQrClaseActivo() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ['qr-clase-activo', user?.id],
    queryFn: async () => (await api.get('/qr/clase/activo')).data,
    enabled: !!user?.id,
    staleTime: 0,
    gcTime: 0,
    refetchOnMount: 'always',
  });
}

export function useGenerarQrCarnet() {
  return useMutation({
    mutationFn: () => api.post('/qr/carnet').then((r) => r.data),
  });
}

export function useGenerarQrClase() {
  return useMutation({
    mutationFn: (grupo_id) => api.post('/qr/clase', { grupo_id }).then((r) => r.data),
  });
}

const BASE = API_BASE;

export function qrImageUrl(token) {
  return `${BASE}/qr/carnet/image?token=${encodeURIComponent(token)}`;
}

export async function fetchQrImageBlob(token) {
  const res = await fetch(qrImageUrl(token), {
    headers: { Authorization: `Bearer ${getAccessToken()}` },
  });
  if (!res.ok) throw new Error('No se pudo cargar la imagen del QR');
  return res.blob();
}
