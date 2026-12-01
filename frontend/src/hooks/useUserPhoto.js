import { useEffect, useState } from 'react';
import { fetchUserPhotoBlobUrl } from '../lib/carnetMedia';

/**
 * Carga la fotografía de perfil desde el endpoint autenticado GET /users/{id}/foto
 * y administra la vida útil de la URL blob generada.
 */
export function useUserPhoto(userId, foto) {
  const isDirect = Boolean(foto && /^(data:|blob:)/i.test(foto));
  const [blobUrl, setBlobUrl] = useState(null);

  useEffect(() => {
    if (!foto || isDirect || !userId) {
      setBlobUrl(null);
      return undefined;
    }

    let active = true;
    let createdUrl = null;

    fetchUserPhotoBlobUrl(userId, foto)
      .then((url) => {
        if (!active) {
          if (url && url.startsWith('blob:')) URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        setBlobUrl(url);
      })
      .catch(() => {
        if (active) setBlobUrl(null);
      });

    return () => {
      active = false;
      if (createdUrl && createdUrl.startsWith('blob:')) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [userId, foto, isDirect]);

  if (!foto) return null;
  return isDirect ? foto : blobUrl;
}
