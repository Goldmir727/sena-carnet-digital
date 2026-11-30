import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from './client';
import { invalidateCarnetQueries } from './carnetCache';

export function useUsers(estado = 'activos') {
  return useQuery({
    queryKey: ['users', { estado }],
    queryFn: async () => (await api.get('/users/', { params: { estado } })).data,
  });
}

export function useUser(id) {
  return useQuery({
    queryKey: ['users', id],
    queryFn: async () => (await api.get(`/users/${id}`)).data,
    enabled: !!id,
  });
}

export function useUsersSearch(q, estado = 'activos') {
  return useQuery({
    queryKey: ['users', 'search', q, estado],
    queryFn: async () => (await api.get('/users/search', { params: { q, estado } })).data,
    enabled: !!q,
  });
}

export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload) => api.post('/users/', payload).then((r) => r.data),
    onSuccess: () => Promise.all([qc.invalidateQueries({ queryKey: ['users'] }), invalidateCarnetQueries(qc)]),
  });
}

export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...payload }) => api.put(`/users/${id}`, payload).then((r) => r.data),
    onSuccess: () => Promise.all([qc.invalidateQueries({ queryKey: ['users'] }), invalidateCarnetQueries(qc)]),
  });
}

export function useDeactivateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id) => api.delete(`/users/${id}`).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });
}
export function useBulkUserStatus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ user_ids, action }) =>
      api.post('/users/bulk-status', { user_ids, action }).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['users'] });
      qc.invalidateQueries({ queryKey: ['users', 'search'] });
    },
  });
}

export function useUploadPhoto() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, file }) => {
      const form = new FormData();
      form.append('file', file);
      return api
        .post(`/users/${id}/foto`, form, { headers: { 'Content-Type': 'multipart/form-data' } })
        .then((r) => r.data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });
}

export function useImportUsersExcel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ file, grupo_id, ficha }) => {
      const form = new FormData();
      if (grupo_id !== undefined && grupo_id !== null) {
        form.append('grupo_id', grupo_id);
      }
      if (ficha !== undefined && ficha !== null && ficha !== '') {
        form.append('ficha', ficha);
      }
      form.append('file', file);
      return api
        .post('/users/import-excel', form, { headers: { 'Content-Type': 'multipart/form-data' } })
        .then((r) => r.data);
    },
    onSuccess: (_d, vars) => {
      const refreshes = [invalidateCarnetQueries(qc), qc.invalidateQueries({ queryKey: ['users'] })];
      if (vars?.grupo_id !== undefined && vars?.grupo_id !== null) {
        refreshes.push(qc.invalidateQueries({ queryKey: ['grupos', vars.grupo_id, 'estudiantes'] }));
      }
      return Promise.all(refreshes);
    },
  });
}

export async function downloadImportTemplate(ficha) {
  const params = ficha ? { ficha } : {};
  const res = await api.get('/users/import-template', { params, responseType: 'blob' });
  const url = URL.createObjectURL(res.data);
  const a = document.createElement('a');
  a.href = url;
  a.download = ficha ? `Plantilla aprendices - Ficha ${ficha}.xlsx` : 'plantilla_aprendices.xlsx';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
