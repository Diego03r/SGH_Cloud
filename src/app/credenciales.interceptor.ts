
import {
  HttpInterceptorFn,
  HttpResponse
} from '@angular/common/http';

import { map } from 'rxjs';

function convertirCampos(
  valor: any,
  direccion: 'snake' | 'camel'
): any {

  if (Array.isArray(valor)) {
    return valor.map(
      elemento => convertirCampos(elemento, direccion)
    );
  }

  if (
    valor !== null &&
    typeof valor === 'object' &&
    Object.getPrototypeOf(valor) === Object.prototype
  ) {

    const resultado: Record<string, any> = {};

    for (const [clave, contenido] of Object.entries(valor)) {

      const nuevaClave = direccion === 'snake'

        ? clave.replace(
            /[A-Z]/g,
            letra => '_' + letra.toLowerCase()
          )

        : clave.replace(
            /_([a-z])/g,
            (_, letra) => letra.toUpperCase()
          );

      resultado[nuevaClave] =
        convertirCampos(contenido, direccion);

      // Conserva los campos originales de FastAPI
      // para mantener la compatibilidad con el login.

      if (direccion === 'camel') {
        resultado[clave] = resultado[nuevaClave];
      }
    }

    return resultado;
  }

  return valor;
}

export const credencialesInterceptor: HttpInterceptorFn =
  (req, next) => {

    const servidorApi =
      `http://${window.location.hostname}:8000`;

    if (!req.url.startsWith(servidorApi + '/api/')) {
      return next(req);
    }

    const token = sessionStorage.getItem('sgh_token');

    const solicitud = req.clone({

      withCredentials: false,

      body: convertirCampos(req.body, 'snake'),

      ...(token
        ? {
            setHeaders: {
              Authorization: `Bearer ${token}`
            }
          }
        : {})

    });

    return next(solicitud).pipe(

      map(evento => {

        if (evento instanceof HttpResponse) {

          return evento.clone({
            body: convertirCampos(evento.body, 'camel')
          });

        }

        return evento;

      })

    );

  };
