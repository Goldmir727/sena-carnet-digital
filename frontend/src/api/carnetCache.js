// Los datos del carnet también cambian desde Usuarios, Fichas y Centros.
export function invalidateCarnetQueries(queryClient) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ['carnet'] }),
    queryClient.invalidateQueries({ queryKey: ['carnets'] }),
  ]);
}
