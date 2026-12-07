import { useEffect, useState } from 'react';
import { fetchUserPhotoBlobUrl } from '../lib/carnetMedia';

/**
 * Carga la fotografía de perfil desde el endpoint autenticado GET /users/{id}/foto
 * y administra la vida útil de la URL blob generada.
 */
export function useUserPhoto(userId, foto) {
  const isDirect = Boolean(foto && /^(data:|blob:)/i.test(foto));
  const shouldFetch = Boolean(foto && !isDirect && userId);
  const key = shouldFetch ? `${userId}|${foto}` : null;
  const [loaded, setLoaded] = useState({ key: null, url: null });

  useEffect(() => {
    if (!shouldFetch) return undefined;

    let active = true;
    let createdUrl = null;

    fetchUserPhotoBlobUrl(userId, foto)
      .then((url) => {
        if (!active) {
          if (url && url.startsWith('blob:')) URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        setLoaded({ key, url });
      })
      .catch(() => {
        if (active) setLoaded({ key, url: null });
      });

    return () => {
      active = false;
      if (createdUrl && createdUrl.startsWith('blob:')) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [userId, foto, isDirect, shouldFetch, key]);

  if (!foto) return null;
  if (isDirect) return foto;
  return loaded.key === key ? loaded.url : null;
}
