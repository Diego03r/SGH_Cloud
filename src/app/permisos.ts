
/**
 * SISTEMA DE GESTIÓN DE HOSPITALIZACIÓN
 * Configuración de roles y permisos
 */

export type RolSGH =
  | 'Administrador'
  | 'Médico'
  | 'Enfermería'
  | 'Recepción';

export type ModuloSGH =
  | 'inicio'
  | 'pacientes'
  | 'camas'
  | 'hospitalizaciones'
  | 'triaje'
  | 'signos'
  | 'medicamentos'
  | 'usuarios';

export type AccionSGH =
  | 'consultar'
  | 'registrar'
  | 'actualizar'
  | 'inactivar'
  | 'reactivar'
  | 'asignar'
  | 'liberar'
  | 'alta'
  | 'administrar'
  | 'gestionarUsuarios';

export interface PermisoSGH {
  modulo: ModuloSGH;
  acciones: AccionSGH[];
}

export interface ConfiguracionRol {
  nombre: RolSGH;
  descripcion: string;
  permisos: PermisoSGH[];
}

export const ROLES_SGH: Record<RolSGH, ConfiguracionRol> = {
  Administrador: {
    nombre: 'Administrador',
    descripcion: 'Administración general del hospital',
    permisos: [
      {
        modulo: 'inicio',
        acciones: ['consultar']
      },
      {
        modulo: 'pacientes',
        acciones: [
          'consultar',
          'registrar',
          'actualizar',
          'inactivar',
          'reactivar'
        ]
      },
      {
        modulo: 'camas',
        acciones: [
          'consultar',
          'registrar',
          'asignar',
          'liberar',
          'actualizar'
        ]
      },
      {
        modulo: 'hospitalizaciones',
        acciones: ['consultar', 'registrar', 'alta']
      },
      {
        modulo: 'triaje',
        acciones: ['consultar', 'registrar']
      },
      {
        modulo: 'signos',
        acciones: ['consultar', 'registrar']
      },
      {
        modulo: 'medicamentos',
        acciones: [
          'consultar',
          'registrar',
          'administrar'
        ]
      },
      {
        modulo: 'usuarios',
        acciones: [
          'consultar',
          'registrar',
          'actualizar',
          'inactivar',
          'reactivar',
          'gestionarUsuarios'
        ]
      }
    ]
  },

  Médico: {
    nombre: 'Médico',
    descripcion: 'Atención y seguimiento médico',
    permisos: [
      {
        modulo: 'inicio',
        acciones: ['consultar']
      },
      {
        modulo: 'pacientes',
        acciones: ['consultar']
      },
      {
        modulo: 'camas',
        acciones: ['consultar']
      },
      {
        modulo: 'hospitalizaciones',
        acciones: ['consultar', 'registrar', 'alta']
      },
      {
        modulo: 'triaje',
        acciones: ['consultar', 'registrar']
      },
      {
        modulo: 'signos',
        acciones: ['consultar', 'registrar']
      },
      {
        modulo: 'medicamentos',
        acciones: ['consultar', 'registrar']
      }
    ]
  },

  Enfermería: {
    nombre: 'Enfermería',
    descripcion: 'Seguimiento y cuidado de pacientes',
    permisos: [
      {
        modulo: 'inicio',
        acciones: ['consultar']
      },
      {
        modulo: 'pacientes',
        acciones: ['consultar']
      },
      {
        modulo: 'camas',
        acciones: ['consultar']
      },
      {
        modulo: 'hospitalizaciones',
        acciones: ['consultar']
      },
      {
        modulo: 'triaje',
        acciones: ['consultar', 'registrar']
      },
      {
        modulo: 'signos',
        acciones: ['consultar', 'registrar']
      },
      {
        modulo: 'medicamentos',
        acciones: ['consultar', 'administrar']
      }
    ]
  },

  Recepción: {
    nombre: 'Recepción',
    descripcion: 'Registro y admisión de pacientes',
    permisos: [
      {
        modulo: 'inicio',
        acciones: ['consultar']
      },
      {
        modulo: 'pacientes',
        acciones: [
          'consultar',
          'registrar',
          'actualizar'
        ]
      },
      {
        modulo: 'camas',
        acciones: ['consultar']
      },
      
{
  modulo: 'hospitalizaciones',
  acciones: ['consultar', 'registrar']
}

    ]
  }
};

/**
 * Verifica que el rol exista.
 */
export function esRolValido(
  rol: string
): rol is RolSGH {
  return Object.prototype.hasOwnProperty.call(
    ROLES_SGH,
    rol
  );
}

/**
 * Comprueba si el usuario puede entrar a un módulo.
 */
export function puedeAcceder(
  rol: string,
  modulo: ModuloSGH
): boolean {
  if (!esRolValido(rol)) {
    return false;
  }

  return ROLES_SGH[rol].permisos.some(
    permiso => permiso.modulo === modulo
  );
}

/**
 * Comprueba si el usuario puede realizar una acción.
 */
export function tienePermiso(
  rol: string,
  modulo: ModuloSGH,
  accion: AccionSGH
): boolean {
  if (!esRolValido(rol)) {
    return false;
  }

  const permiso = ROLES_SGH[rol].permisos.find(
    permiso => permiso.modulo === modulo
  );

  return permiso?.acciones.includes(accion) ?? false;
}

/**
 * Devuelve los módulos disponibles para un rol.
 */
export function obtenerModulos(
  rol: string
): ModuloSGH[] {
  if (!esRolValido(rol)) {
    return [];
  }

  return ROLES_SGH[rol].permisos.map(
    permiso => permiso.modulo
  );
}

/**
 * Devuelve el nombre del cargo.
 */
export function obtenerNombreRol(
  rol: string
): string {
  return esRolValido(rol)
    ? ROLES_SGH[rol].nombre
    : 'Usuario sin rol';
}
