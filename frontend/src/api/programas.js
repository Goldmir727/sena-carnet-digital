import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from './client';
import { invalidateCarnetQueries } from './carnetCache';

export function useProgramas() {
  return useQuery({
    queryKey: ['programas'],
    queryFn: async () => (await api.get('/programas/')).data,
  });
}

export function useCreatePrograma() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload) => api.post('/programas/', payload).then((r) => r.data),
    onSuccess: () => Promise.all([qc.invalidateQueries({ queryKey: ['programas'] }), qc.invalidateQueries({ queryKey: ['grupos'] }), invalidateCarnetQueries(qc)]),
  });
}

export function useUpdatePrograma() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...payload }) => api.put(`/programas/${id}`, payload).then((r) => r.data),
    onSuccess: () => Promise.all([qc.invalidateQueries({ queryKey: ['programas'] }), qc.invalidateQueries({ queryKey: ['grupos'] }), invalidateCarnetQueries(qc)]),
  });
}
