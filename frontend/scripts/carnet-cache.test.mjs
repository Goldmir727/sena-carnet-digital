import test from 'node:test';
import assert from 'node:assert/strict';
import { invalidateCarnetQueries } from '../src/api/carnetCache.js';

test('actualizar datos invalida carnet propio y lista/detalles administrativos', async () => {
  const keys = [];
  const client = { invalidateQueries: async ({ queryKey }) => keys.push(queryKey) };
  await invalidateCarnetQueries(client);
  assert.deepEqual(keys, [['carnet'], ['carnets']]);
});
