
import {
  Component,
  HostListener,
  computed,
  inject,
  OnDestroy,
  signal
} from '@angular/core';

import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';

import {
  AccionSGH,
  ModuloSGH,
  puedeAcceder,
  tienePermiso,
  obtenerNombreRol
} from './permisos';

// ==========================================
// MODELOS DEL SISTEMA
// ==========================================

interface PacienteApi {
  documento: string;
  nombreCompleto?: string;
  nombre_completo?: string;
  edad: number;
  activo: boolean;
  fechaRegistro: string;
}

interface Paciente {
  documento: string;
  nombre: string;
  edad: number;
  activo: boolean;
}

type EstadoCama = 'Disponible' | 'Ocupada' | 'Limpieza';

interface CamaApi {
  id_cama?: number;
  numero_cama?: string;
  habitacion?: string;
  numeroCama?: string;
  area: string;
  estado: EstadoCama;
  documentoPaciente: string | null;
}

interface Cama {
  idCama?: number;
  habitacion: string;
  numero: string;
  area: string;
  estado: EstadoCama;
  documentoPaciente: string | null;
}

interface HospitalizacionApi {
  id_hospitalizacion: number;
  documento_paciente: string;
  id_cama: number;
  diagnostico: string;
  observaciones?: string | null;
  fecha_ingreso: string;
  fecha_alta: string | null;
  motivo_alta?: string | null;
  estado: 'Activa' | 'Finalizada';
}

interface Hospitalizacion {
  id: number;
  idCama: number;
  documentoPaciente: string;
  numeroCama: string;
  motivo: string;
  observaciones?: string | null;
  fechaIngreso: string;
  fechaAlta: string | null;
  estado: 'Activa' | 'Finalizada';
}

type PrioridadTriaje =
  'Rojo' | 'Naranja' | 'Amarillo' | 'Verde' | 'Azul';

interface TriajeApi {
  id: number;
  documento_paciente: string;
  motivo_consulta: string;
  nivel: number;
  temperatura: number | null;
  frecuencia_cardiaca: number | null;
  saturacion_oxigeno: number | null;
  observaciones: string;
  registrado_por: string;
  fecha_registro: string;
}

interface Triaje {
  id: number;
  documentoPaciente: string;
  motivoConsulta: string;
  prioridad: PrioridadTriaje;
  temperatura: number | null;
  frecuenciaCardiaca: number | null;
  saturacionOxigeno: number | null;
  fecha: string;
}

interface SignosVitalesApi {
  idSignosVitales: number;
  documentoPaciente: string;
  presionSistolica: number;
  presionDiastolica: number;
  temperatura: number;
  frecuenciaCardiaca: number;
  frecuenciaRespiratoria: number;
  saturacionOxigeno: number;
  fecha: string;
  id?: number;
  fecha_registro?: string;
  documento_paciente?: string;
  presion_sistolica?: number;
  presion_diastolica?: number;
  frecuencia_cardiaca?: number;
  frecuencia_respiratoria?: number;
  saturacion_oxigeno?: number;
}

interface SignosVitales {
  id: number;
  documentoPaciente: string;
  presionSistolica: number;
  presionDiastolica: number;
  temperatura: number;
  frecuenciaCardiaca: number;
  frecuenciaRespiratoria: number;
  saturacionOxigeno: number;
  fecha: string;
}

type EstadoMedicamento = 'Pendiente' | 'Administrado' | 'Cancelado';

interface MedicamentoApi {
  id_medicamento: number;
  documento_paciente: string;
  nombre: string;
  dosis: string;
  via_administracion: string;
  frecuencia: string;
  observaciones: string;
  fecha_registro: string;
  fecha_administracion: string | null;
  fecha_vencimiento: string | null;
  estado: EstadoMedicamento;
}

interface Medicamento {
  id: number;
  documentoPaciente: string;
  nombre: string;
  dosis: string;
  viaAdministracion: string;
  frecuencia: string;
  observaciones: string;
  fechaRegistro: string;
  fechaAdministracion: string | null;
  fechaVencimiento: string | null;
  estado: EstadoMedicamento;
}

interface UsuarioSGH {
  idUsuario: number;
  nombreUsuario: string;
  nombreCompleto: string;
  rol: string;
  activo?: boolean;
  solicitudPendiente?: boolean;
  fechaCreacion?: string;
}

interface RespuestaLogin {
  access_token?: string;
  token?: string;
  accessToken?: string;
  mensaje?: string;
  usuario?: UsuarioSGH | string;
  id?: number;
  nombre_completo?: string;
  rol?: string;
  activo?: boolean;
  fecha_registro?: string;
}

interface RespuestaMensaje {
  mensaje?: string;
}

@Component({
  selector: 'app-root',
  standalone: true,
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App implements OnDestroy {

  private readonly http = inject(HttpClient);

  resultadosOperacion = signal<Record<string, { texto: string; tipo: string }>>({});
  avisosOperacion = signal<{ id: number; texto: string; tipo: string }[]>([]);
  private secuenciaAviso = 0;
  private temporizadoresAviso = new Map<number, ReturnType<typeof setTimeout>>();

  private publicarResultado(clave: string, tipo: string, texto: string, destino: { set: (valor: string) => void }): void {
    destino.set(texto);
    this.resultadosOperacion.update(actual => ({ ...actual, [clave]: { texto, tipo } }));
    const id = ++this.secuenciaAviso;
    this.avisosOperacion.update(actual => [...actual, { id, texto, tipo }]);
    this.temporizadoresAviso.set(id, setTimeout(() => this.cerrarAvisoOperacion(id), 5000));
  }

  cerrarAvisoOperacion(id: number): void {
    const timer = this.temporizadoresAviso.get(id);
    if (timer !== undefined) clearTimeout(timer);
    this.temporizadoresAviso.delete(id);
    this.avisosOperacion.update(actual => actual.filter(aviso => aviso.id !== id));
  }

  private limpiarAvisosOperacion(): void {
    this.temporizadoresAviso.forEach(timer => clearTimeout(timer));
    this.temporizadoresAviso.clear();
    this.avisosOperacion.set([]);
    this.resultadosOperacion.set({});
  }

  tituloResultado(tipo: string): string {
    return tipo === 'exito' ? 'Operación exitosa' : tipo === 'error' ? 'Error' : tipo === 'advertencia' ? 'Advertencia' : 'Información';
  }


  // ==========================================
  // CONEXIÓN CON EL BACKEND
  // ==========================================

  private readonly servidorApi =
    `http://${window.location.hostname}:8000`;

  private readonly apiPacientes =
    `${this.servidorApi}/api/pacientes`;

  private readonly apiCamas =
    `${this.servidorApi}/api/camas`;

  private readonly apiHospitalizaciones =
    `${this.servidorApi}/api/hospitalizaciones`;

  private readonly apiTriajes =
    `${this.servidorApi}/api/triage`;

  private readonly apiSignosVitales =
    `${this.servidorApi}/api/signos-vitales`;

  private readonly apiMedicamentos =
    `${this.servidorApi}/api/medicamentos`;

  private readonly apiLogin =
    `${this.servidorApi}/api/auth/login`;

  private readonly apiSesion =
    `${this.servidorApi}/api/auth/me`;

  private readonly apiUsuarios =
    `${this.servidorApi}/api/usuarios`;

  private readonly claveSesion = 'sgh_sesion';

  // ==========================================
  // AUTENTICACIÓN
  // ==========================================

  sesionIniciada = signal(false);
  usuarioActual = signal('');
  nombreUsuarioActual = signal('');
  rolUsuarioActual = signal('');
  mensajeLogin = signal('');
  procesandoLogin = signal(false);
  mostrandoRegistro = signal(false);
  mostrandoRecuperacion = signal(false);
  mensajeRecuperacion = signal('');
  recuperacionExitosa = signal(false);
  procesandoRecuperacion = signal(false);
  readonly preguntasSeguridad = ["¿Cuál es el nombre de tu primera mascota?", "¿En qué ciudad naciste?", "¿Cuál es el nombre de tu colegio?", "¿Cuál es tu comida favorita?", "¿Cuál es el nombre de tu mejor amigo de la infancia?", "¿Cuál es tu película favorita?"];
  preguntaRecuperacion = signal('');
  usuarioPregunta = signal('');
  consultandoPregunta = signal(false);
  private versionPregunta = 0;

  invalidarPregunta(): void {
    this.versionPregunta++;
    this.preguntaRecuperacion.set('');
    this.usuarioPregunta.set('');
    this.consultandoPregunta.set(false);
  }

  consultarPregunta(nombre: string): void {
    this.invalidarPregunta();
    nombre = nombre.trim();
    if (nombre.length < 3 || nombre.length > 50) {
      this.publicarResultado('recuperarContrasena', 'advertencia', 'Ingresa un usuario válido.', this.mensajeRecuperacion);
      return;
    }
    const version = this.versionPregunta;
    this.consultandoPregunta.set(true);
    this.mensajeRecuperacion.set('');
    this.http.get<{ pregunta_seguridad: string }>(`${this.servidorApi}/api/auth/pregunta/${encodeURIComponent(nombre)}`).subscribe({
      next: r => { if (version !== this.versionPregunta) return; this.consultandoPregunta.set(false); this.usuarioPregunta.set(nombre); this.preguntaRecuperacion.set(r.pregunta_seguridad); },
      error: e => { if (version !== this.versionPregunta) return; this.consultandoPregunta.set(false); this.publicarResultado('recuperarContrasena', 'error', this.mensajeError(e), this.mensajeRecuperacion); }
    });
  }
  mostrandoConfigurarSeguridad = signal(false);
  mensajeSeguridad = signal('');
  procesandoSeguridad = signal(false);
  seguridadExitosa = signal(false);
  gestionandoUsuario = signal(false);
  private versionUsuarios = 0;

  alternarRecuperacion(): void {
    this.invalidarPregunta();
    this.mostrandoRecuperacion.update(v => !v);
    this.mostrandoRegistro.set(false);
    this.mensajeRecuperacion.set('');
    this.recuperacionExitosa.set(false);
    this.mensajeLogin.set('');
  }

  recuperarContrasena(nombreUsuario: string, respuestaSeguridad: string, contrasena: string, confirmarContrasena: string): void {
    if (this.procesandoRecuperacion()) return;
    if (!this.preguntaRecuperacion() || this.usuarioPregunta() !== nombreUsuario.trim() || respuestaSeguridad.trim().length < 4 || respuestaSeguridad.trim().length > 128) {
      this.publicarResultado('recuperarContrasena', 'advertencia', 'Consulta tu pregunta e ingresa una respuesta de 4 a 128 caracteres.', this.mensajeRecuperacion);
      return;
    }
    if (!contrasena.trim() || contrasena.length < 4 || contrasena.length > 128 || contrasena !== confirmarContrasena) {
      this.publicarResultado('recuperarContrasena', 'advertencia', 'Verifica que las contraseñas coincidan y tengan entre 4 y 128 caracteres.', this.mensajeRecuperacion);
      return;
    }
    this.procesandoRecuperacion.set(true);
    this.recuperacionExitosa.set(false);
    this.http.post<RespuestaMensaje>(`${this.servidorApi}/api/auth/recuperar`, {
      usuario: nombreUsuario.trim(), respuesta_seguridad: respuestaSeguridad.trim(), nueva_contrasena: contrasena
    }).subscribe({
      next: r => { this.procesandoRecuperacion.set(false); this.recuperacionExitosa.set(true); this.publicarResultado('recuperarContrasena', 'exito', r.mensaje ?? 'Contraseña actualizada.', this.mensajeRecuperacion); },
      error: e => { this.procesandoRecuperacion.set(false); this.publicarResultado('recuperarContrasena', 'error', this.mensajeError(e), this.mensajeRecuperacion); }
    });
  }

  alternarConfigurarSeguridad(): void {
    if (this.procesandoSeguridad()) return;
    this.mostrandoConfigurarSeguridad.update(v => !v);
    this.mensajeSeguridad.set('');
    this.seguridadExitosa.set(false);
  }

  configurarSeguridad(contrasena: string, respuestaSeguridad: string, preguntaSeguridad: string): void {
    if (!this.sesionIniciada() || this.procesandoSeguridad()) return;
    if (!contrasena || !this.preguntasSeguridad.includes(preguntaSeguridad) || respuestaSeguridad.trim().length < 4 || respuestaSeguridad.trim().length > 128) {
      this.publicarResultado('configurarSeguridad', 'advertencia', 'Ingresa tu contraseña actual y una respuesta de 4 a 128 caracteres.', this.mensajeSeguridad);
      return;
    }
    this.procesandoSeguridad.set(true);
    this.seguridadExitosa.set(false);
    this.http.put<RespuestaMensaje>(`${this.servidorApi}/api/auth/pregunta`, {
      contrasena_actual: contrasena, respuesta_seguridad: respuestaSeguridad.trim(), pregunta_seguridad: preguntaSeguridad
    }).subscribe({
      next: r => { this.procesandoSeguridad.set(false); this.seguridadExitosa.set(true); this.publicarResultado('configurarSeguridad', 'exito', r.mensaje ?? 'Pregunta configurada.', this.mensajeSeguridad); },
      error: e => { this.procesandoSeguridad.set(false); this.publicarResultado('configurarSeguridad', 'error', this.mensajeError(e), this.mensajeSeguridad); }
    });
  }

  mensajeRegistro = signal('');
  registroExitoso = signal(false);
  procesandoRegistro = signal(false);
  readonly limiteCamas = 50;
  cuposCamas = computed(() => Math.max(0, this.limiteCamas - this.totalCamas()));

  alternarRegistro(): void {
    this.mostrandoRegistro.update(v => !v);
    this.mensajeRegistro.set('');
    this.registroExitoso.set(false);
    this.mensajeLogin.set('');
  }

  registrarCuenta(nombreCompleto: string, nombreUsuario: string, contrasena: string, confirmarContrasena: string, respuestaSeguridad: string, preguntaSeguridad: string): void {
    if (this.procesandoRegistro()) return;
    if (!this.preguntasSeguridad.includes(preguntaSeguridad) || respuestaSeguridad.trim().length < 4 || respuestaSeguridad.trim().length > 128) {
      this.publicarResultado('registrarCuenta', 'advertencia', 'La respuesta de seguridad debe tener entre 4 y 128 caracteres.', this.mensajeRegistro);
      return;
    }
    if (!contrasena.trim() || contrasena.length < 4 || contrasena.length > 128) {
      this.publicarResultado('registrarCuenta', 'advertencia', 'La contraseña debe tener entre 4 y 128 caracteres.', this.mensajeRegistro);
      return;
    }
    if (contrasena !== confirmarContrasena) {
      this.publicarResultado('registrarCuenta', 'advertencia', 'Las contraseñas no coinciden.', this.mensajeRegistro);
      return;
    }
    this.procesandoRegistro.set(true);
    this.registroExitoso.set(false);
    this.mensajeRegistro.set('');
    this.http.post<RespuestaLogin>(`${this.servidorApi}/api/auth/registro`, {
      nombre_completo: nombreCompleto.trim(), usuario: nombreUsuario.trim(), contrasena, respuesta_seguridad: respuestaSeguridad.trim(), pregunta_seguridad: preguntaSeguridad
    }).subscribe({
      next: r => {
        this.procesandoRegistro.set(false);
        const usuario = this.normalizarUsuario(r);
        if (!usuario) {
          this.publicarResultado('registrarCuenta', 'advertencia', 'La cuenta fue registrada, pero no se pudo iniciar la sesión automáticamente. Intenta iniciar sesión.', this.mensajeRegistro);
          return;
        }
        this.registroExitoso.set(true);
        this.publicarResultado('registrarCuenta', 'exito', r.mensaje || 'Registro exitoso. Bienvenido al SGH.', this.mensajeRegistro);
        this.mostrandoRegistro.set(false);
        this.mostrandoRecuperacion.set(false);
        const token = r.access_token ?? r.token ?? r.accessToken;
        if (token) { sessionStorage.setItem('sgh_token', token); this.aplicarUsuario(usuario); }
        else { this.mensajeLogin.set('Cuenta registrada. Inicia sesión cuando esté autorizada.'); }
      },
      error: e => { this.procesandoRegistro.set(false); this.publicarResultado('registrarCuenta', 'error', this.mensajeError(e), this.mensajeRegistro); }
    });
  }

  verificandoSesion = signal(true);

  // ==========================================
  // PERMISOS
  // ==========================================

  puedeAcceder(modulo: ModuloSGH): boolean {
    return this.sesionIniciada() &&
      puedeAcceder(this.rolUsuarioActual(), modulo);
  }

  tienePermiso(
    modulo: ModuloSGH,
    accion: AccionSGH
  ): boolean {
    return this.sesionIniciada() &&
      tienePermiso(
        this.rolUsuarioActual(),
        modulo,
        accion
      );
  }

  nombreRol = computed(() =>
    obtenerNombreRol(this.rolUsuarioActual())
  );

  esAdministrador = computed(() =>
    this.rolUsuarioActual() === 'Administrador'
  );

  esMedico = computed(() =>
    this.rolUsuarioActual() === 'Médico'
  );

  esEnfermeria = computed(() =>
    this.rolUsuarioActual() === 'Enfermería'
  );

  esRecepcion = computed(() =>
    this.rolUsuarioActual() === 'Recepción'
  );

  // ==========================================
  // MENÚ Y NOTIFICACIONES
  // ==========================================

  menuAbierto = signal(true);
  notificacionesAbiertas = signal(false);
  menuCuentaAbierto = signal(false);
  configuracionCuentaAbierta = signal(false);

  alternarMenuCuenta(): void {
    const abrir = !this.menuCuentaAbierto();
    this.cerrarMenuCuenta();
    this.menuCuentaAbierto.set(abrir);
    this.notificacionesAbiertas.set(false);
  }

  alternarConfiguracionCuenta(): void {
    this.configuracionCuentaAbierta.update(valor => !valor);
  }

  cerrarMenuCuenta(): void {
    this.menuCuentaAbierto.set(false);
    this.configuracionCuentaAbierta.set(false);
  }

  abrirRecuperacionDesdeMenu(): void {
    this.cerrarMenuCuenta();
    if (!this.mostrandoConfigurarSeguridad()) {
      this.alternarConfigurarSeguridad();
    }
  }

  @HostListener('document:click', ['$event'])
  cerrarMenuCuentaFuera(evento: MouseEvent): void {
    const elemento = evento.target;
    if (elemento instanceof Element && !elemento.closest('.sgh-menu-cuenta')) {
      this.cerrarMenuCuenta();
    }
  }

  @HostListener('document:keydown.escape')
  cerrarMenuCuentaConEscape(): void {
    this.cerrarMenuCuenta();
  }

  alternarMenu(): void {
    this.cerrarMenuCuenta();
    this.menuAbierto.update(abierto => !abierto);
    this.notificacionesAbiertas.set(false);
  }

  cerrarMenuMovil(): void {
    if (window.innerWidth <= 700) {
      this.menuAbierto.set(false);
    }
  }

  alternarNotificaciones(): void {
    this.cerrarMenuCuenta();
    this.notificacionesAbiertas.update(abiertas => !abiertas);
  }

  private registrosVistos = signal<number[]>([]);

  private claveRegistrosVistos(): string {
    return `sgh_registros_vistos_${this.usuarioActual()}`;
  }

  private cargarRegistrosVistos(): void {
    try {
      const datos: unknown = JSON.parse(localStorage.getItem(this.claveRegistrosVistos()) || '[]');
      this.registrosVistos.set(Array.isArray(datos) ? datos.filter((id): id is number => typeof id === 'number') : []);
    } catch { this.registrosVistos.set([]); }
  }

  nuevosRegistros = computed(() => {
    if (!this.sesionIniciada() || !this.esAdministrador()) return [];
    const ahora = this.fechaHoraActual().getTime();
    const vistos = new Set(this.registrosVistos());
    return this.usuarios().filter(u => {
      const fecha = new Date(u.fechaCreacion || '').getTime();
      return u.nombreUsuario !== this.usuarioActual() && !u.solicitudPendiente &&
        !vistos.has(u.idUsuario) && fecha <= ahora && ahora - fecha < 86400000;
    });
  });

  marcarRegistrosVistos(): void {
    const ids = [...new Set([...this.registrosVistos(), ...this.nuevosRegistros().map(u => u.idUsuario)])];
    this.registrosVistos.set(ids);
    try { localStorage.setItem(this.claveRegistrosVistos(), JSON.stringify(ids)); } catch { /* lectura válida durante esta sesión */ }
  }

  notificaciones = computed(() => {
    const avisos: { titulo: string; detalle: string; modulo: ModuloSGH }[] = [];

    if (this.puedeAcceder('camas') && this.camasEnLimpieza() > 0) {
      avisos.push({
        titulo: 'Camas en limpieza',
        detalle: `${this.camasEnLimpieza()} cama(s) pendientes de limpieza.`,
        modulo: 'camas'
      });
    }

    if (this.puedeAcceder('medicamentos') && this.medicamentosPendientes() > 0) {
      avisos.push({
        titulo: 'Medicamentos pendientes',
        detalle: `${this.medicamentosPendientes()} medicamento(s) sin administrar.`,
        modulo: 'medicamentos'
      });
    }

    if (this.puedeAcceder('medicamentos')) {
      const pendientes = this.medicamentos().filter(m => m.estado === 'Pendiente');
      const alertas = pendientes.filter(m => this.estadoVencimiento(m.fechaVencimiento) !== 'Vigente').length;
      if (alertas) avisos.push({ titulo: 'Alertas de vencimiento', detalle: `${alertas} medicamento(s) vencidos, próximos a vencer o sin fecha.`, modulo: 'medicamentos' });
    }
    if (this.sesionIniciada() && this.esAdministrador()) {
      const nuevos = this.nuevosRegistros();
      if (nuevos.length) avisos.push({
        titulo: nuevos.length === 1 ? 'Nuevo usuario registrado' : 'Nuevos usuarios registrados',
        detalle: nuevos.map(u => `${u.nombreCompleto} (${u.nombreUsuario}) · ${u.rol}`).join('; '),
        modulo: 'usuarios'
      });
      const pendientes = this.usuarios().filter(u => !u.activo && u.solicitudPendiente);
      if (pendientes.length) avisos.push({
        titulo: "Solicitudes de acceso",
        detalle: `${pendientes.length} solicitud(es) pendientes: ${pendientes.map(u => u.nombreCompleto + " (" + u.nombreUsuario + ")").join(", ")}. Revisar solicitudes.`,
        modulo: "usuarios"
      });
    }
    return avisos;
  });

  abrirAviso(modulo: ModuloSGH): void {
    this.notificacionesAbiertas.set(false);
    this.cambiarModulo(modulo);
    this.cerrarMenuMovil();
  }

  // ==========================================
  // FECHA Y HORA
  // ==========================================

  fechaHoraActual = signal(new Date());

  fechaActual = computed(() => {
    const fecha = new Intl.DateTimeFormat('es-CO', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric'
    }).format(this.fechaHoraActual());

    return fecha.charAt(0).toUpperCase() + fecha.slice(1);
  });

  horaActual = computed(() =>
    new Intl.DateTimeFormat('es-CO', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      hourCycle: 'h23'
    }).format(this.fechaHoraActual())
  );

  private readonly intervaloReloj: ReturnType<typeof setInterval>;

  private readonly intervaloSolicitudes: ReturnType<typeof setInterval>;
  private consultandoSolicitudes = false;

  constructor() {
    this.intervaloSolicitudes = setInterval(() => {
      if (this.sesionIniciada() && this.esAdministrador() && !this.gestionandoUsuario() && !this.eliminandoUsuario() && !this.consultandoSolicitudes) {
        this.cargarUsuariosDesdeApi(true);
      }
    }, 3000);
    this.intervaloReloj = setInterval(
      () => this.fechaHoraActual.set(new Date()),
      1000
    );

    this.restaurarSesion();
  }

  ngOnDestroy(): void {
    this.limpiarAvisosOperacion();
    clearInterval(this.intervaloReloj);
    clearInterval(this.intervaloSolicitudes);
  }

  // ==========================================
  // INICIO DE SESIÓN
  // ==========================================

  private normalizarUsuario(respuesta: unknown): UsuarioSGH | undefined {
    if (!respuesta || typeof respuesta !== 'object') return undefined;
    const r = respuesta as Record<string, unknown>;
    const u = r['usuario'] && typeof r['usuario'] === 'object'
      ? r['usuario'] as Record<string, unknown> : r;
    const nombre = u['nombreUsuario'] ?? u['usuario'];
    const rol = u['rol'];
    if (typeof nombre !== 'string' || !nombre || typeof rol !== 'string') return undefined;
    return {
      idUsuario: Number(u['idUsuario'] ?? u['id'] ?? 0),
      nombreUsuario: nombre,
      nombreCompleto: String(u['nombreCompleto'] ?? u['nombre_completo'] ?? nombre),
      rol,
      activo: u['activo'] !== false,
      fechaCreacion: String(u['fechaCreacion'] ?? u['fecha_registro'] ?? '')
    };
  }

  private aplicarUsuario(usuario: UsuarioSGH): void {
    this.usuarioActual.set(usuario.nombreUsuario);

    this.nombreUsuarioActual.set(
      usuario.nombreCompleto || usuario.nombreUsuario
    );

    this.rolUsuarioActual.set(usuario.rol);
    this.cargarRegistrosVistos();
    this.sesionIniciada.set(true);
    this.moduloActual.set('inicio');
    this.menuAbierto.set(window.innerWidth > 700);
    this.notificacionesAbiertas.set(false);

    sessionStorage.setItem(
      this.claveSesion,
      JSON.stringify({
        nombreUsuario: usuario.nombreUsuario,
        nombreCompleto: usuario.nombreCompleto,
        rol: usuario.rol
      })
    );

    this.cargarDatosIniciales();
  }

  private restaurarSesion(): void {
    this.verificandoSesion.set(true);
    if (!sessionStorage.getItem('sgh_token')) {
      this.verificandoSesion.set(false);
      this.limpiarSesion();
      return;
    }

    this.http.get<{
      usuario?: UsuarioSGH;
      autenticado?: boolean;
      nombreUsuario?: string;
    }>(this.apiSesion).subscribe({
      next: respuesta => {
        this.verificandoSesion.set(false);

        const usuario = this.normalizarUsuario(respuesta);
        if (usuario?.nombreUsuario) {
          this.aplicarUsuario(usuario);
        } else {
          this.limpiarSesion();
        }
      },
      error: () => {
        this.verificandoSesion.set(false);
        this.limpiarSesion();
      }
    });
  }

  iniciarSesion(
    nombreUsuario: string,
    contrasena: string
  ): void {
    nombreUsuario = nombreUsuario.trim();

    if (!nombreUsuario || !contrasena) {
      this.mensajeLogin.set(
        'Ingresa tu usuario y contraseña.'
      );
      return;
    }

    if (this.procesandoLogin()) return;

    this.procesandoLogin.set(true);
    this.mensajeLogin.set('');

    this.http.post<RespuestaLogin>(
      this.apiLogin,
      { usuario: nombreUsuario, contrasena }
    ).subscribe({
      next: respuesta => {
        this.procesandoLogin.set(false);

        const usuario = this.normalizarUsuario(respuesta);
        if (!usuario) {
          this.mensajeLogin.set(
            'El servidor no devolvió los datos del usuario.'
          );
          return;
        }

        const token = respuesta.access_token ?? respuesta.token ?? respuesta.accessToken;
        if (!token) { this.mensajeLogin.set('El servidor no devolvió el token JWT.'); return; }
        sessionStorage.setItem('sgh_token', token);
        this.aplicarUsuario(usuario);
      },
      error: (error: HttpErrorResponse) => {
        this.procesandoLogin.set(false);

        this.mensajeLogin.set(
          error.status === 401
            ? 'Usuario o contraseña incorrectos.'
            : this.mensajeError(error)
        );
      }
    });
  }

  cerrarSesion(): void {
    this.limpiarSesion();
  }

  private limpiarSesion(): void {
    this.limpiarAvisosOperacion();
    this.cerrarMenuCuenta();
    this.registroExitoso.set(false);
    this.mensajeRegistro.set('');
    this.versionUsuarios++;
    this.consultandoSolicitudes = false;
    this.registrosVistos.set([]);
    this.mostrandoConfigurarSeguridad.set(false);
    this.mensajeSeguridad.set('');
    this.seguridadExitosa.set(false);
    this.gestionandoUsuario.set(false);
    this.eliminandoUsuario.set(false);
    sessionStorage.removeItem(this.claveSesion);
    sessionStorage.removeItem('sgh_token');

    this.sesionIniciada.set(false);
    this.usuarioActual.set('');
    this.nombreUsuarioActual.set('');
    this.rolUsuarioActual.set('');
    this.moduloActual.set('inicio');

    this.pacientes.set([]);
    this.camas.set([]);
    this.hospitalizaciones.set([]);
    this.triajes.set([]);
    this.signosVitales.set([]);
    this.medicamentos.set([]);
    this.menuUsuarioAbierto.set(null);
    this.usuarioPorEliminar.set(null);
    this.usuarios.set([]);
    this.resultadoBusqueda.set(null);
  }

  private cargarDatosIniciales(): void {
    this.cargarPacientesDesdeApi();
    this.cargarCamasDesdeApi();
    this.cargarHospitalizacionesDesdeApi();
    this.cargarTriajesDesdeApi();
    this.cargarSignosVitalesDesdeApi();
    this.cargarMedicamentosDesdeApi();

    if (this.esAdministrador()) {
      this.cargarUsuariosDesdeApi();
    }
  }

  // ==========================================
  // ESTADO DEL SISTEMA
  // ==========================================

  pacientes = signal<Paciente[]>([]);
  camas = signal<Cama[]>([]);
  hospitalizaciones = signal<Hospitalizacion[]>([]);
  triajes = signal<Triaje[]>([]);
  signosVitales = signal<SignosVitales[]>([]);
  medicamentos = signal<Medicamento[]>([]);
  usuarios = signal<UsuarioSGH[]>([]);

  mensaje = signal('');
  mensajeCamas = signal('');
  mensajeHospitalizaciones = signal('');
  mensajeTriaje = signal('');
  mensajeSignosVitales = signal('');
  mensajeMedicamentos = signal('');
  mensajeUsuarios = signal('');

  documentoBusqueda = signal('');
  resultadoBusqueda = signal<Paciente | null>(null);

  moduloActual = signal<ModuloSGH>('inicio');

  cambiarModulo(modulo: ModuloSGH): void {
    if (!this.puedeAcceder(modulo)) {
      return;
    }

    this.cerrarMenuCuenta();
    this.moduloActual.set(modulo);
    this.cerrarMenuMovil();
    this.notificacionesAbiertas.set(false);

    if (modulo === 'usuarios') {
      this.cargarUsuariosDesdeApi();
    }

    window.scrollTo({
      top: 0,
      behavior: 'smooth'
    });
  }

  // ==========================================
  // INDICADORES DEL PANEL
  // ==========================================

  totalPacientes = computed(() =>
    this.pacientes().length
  );

  pacientesActivos = computed(() =>
    this.pacientes().filter(p => p.activo).length
  );

  totalCamas = computed(() =>
    this.camas().length
  );

  camasDisponibles = computed(() =>
    this.camas().filter(c =>
      c.estado === 'Disponible'
    ).length
  );

  camasOcupadas = computed(() =>
    this.camas().filter(c =>
      c.estado === 'Ocupada'
    ).length
  );

  camasEnLimpieza = computed(() =>
    this.camas().filter(c =>
      c.estado === 'Limpieza'
    ).length
  );

  hospitalizacionesActivas = computed(() =>
    this.hospitalizaciones().filter(h =>
      h.estado === 'Activa'
    )
  );

  hospitalizacionesFinalizadas = computed(() =>
    this.hospitalizaciones().filter(h =>
      h.estado === 'Finalizada'
    )
  );

  triajesRecientes = computed(() =>
    [...this.triajes()].sort((a, b) => b.id - a.id)
  );

  signosVitalesRecientes = computed(() =>
    [...this.signosVitales()].sort((a, b) => b.id - a.id)
  );

  medicamentosRecientes = computed(() =>
    [...this.medicamentos()].sort((a, b) => b.id - a.id)
  );

  medicamentosPendientes = computed(() =>
    this.medicamentos().filter(m =>
      m.estado === 'Pendiente'
    ).length
  );

  medicamentosAdministrados = computed(() =>
    this.medicamentos().filter(m =>
      m.estado === 'Administrado'
    ).length
  );

  totalUsuarios = computed(() =>
    this.usuarios().length
  );

  usuariosActivos = computed(() =>
    this.usuarios().filter(u => u.activo).length
  );

  // ==========================================
  // MANEJO DE ERRORES
  // ==========================================

  private mensajeError(error: HttpErrorResponse): string {
    if (error.status === 0) {
      return `No se pudo conectar al backend en ${this.servidorApi}.`;
    }

    if (error.status === 401) {
      return 'Tu sesión no está autorizada o ha expirado. Vuelve a iniciar sesión.';
    }

    if (error.status === 403) {
      return 'Tu rol no tiene permisos para realizar esta operación.';
    }

    const mensaje = error.error?.mensaje ?? error.error?.detail;

    return typeof mensaje === 'string'
      ? mensaje
      : `Error del servidor (${error.status}).`;
  }

  private autorizado(
    modulo: ModuloSGH,
    accion: AccionSGH,
    destino: {
      set: (mensaje: string) => void;
    }
  ): boolean {
    if (this.tienePermiso(modulo, accion)) {
      return true;
    }

    destino.set(
      'No tienes permisos para realizar esta operación.'
    );

    return false;
  }

  // ==========================================
  // PACIENTES
  // ==========================================

  private convertirPaciente(p: PacienteApi): Paciente {
    return {
      documento: p.documento,
      nombre: p.nombre_completo ?? p.nombreCompleto ?? '',
      edad: p.edad,
      activo: p.activo
    };
  }

  cargarPacientesDesdeApi(): void {
    if (!this.puedeAcceder('pacientes')) return;

    this.http.get<PacienteApi[]>(
      this.apiPacientes
    ).subscribe({
      next: datos => this.pacientes.set(
        datos.map(p => this.convertirPaciente(p))
      ),
      error: error =>
        this.mensaje.set(this.mensajeError(error))
    });
  }

  buscarPaciente(documento: string): void {
    if (!this.autorizado(
      'pacientes', 'consultar', this.mensaje
    )) return;

    documento = documento.trim();

    if (!documento) {
      this.resultadoBusqueda.set(null);
      this.publicarResultado('buscarPaciente', 'advertencia', 'Ingrese un documento para buscar.', this.mensaje);
      return;
    }

    this.http.get<PacienteApi>(
      `${this.apiPacientes}/${encodeURIComponent(documento)}`
    ).subscribe({
      next: dato => {
        this.resultadoBusqueda.set(
          this.convertirPaciente(dato)
        );
        this.publicarResultado('buscarPaciente', 'info', 'Paciente encontrado correctamente.', this.mensaje);
      },
      error: (error: HttpErrorResponse) => {
        this.resultadoBusqueda.set(null);
        this.publicarResultado('buscarPaciente', 'error', error.status === 404
            ? 'No se encontró ningún paciente con ese documento.'
            : this.mensajeError(error), this.mensaje);
      }
    });
  }

  registrarPaciente(
    documento: string,
    nombre: string,
    edad: number
  ): void {
    if (!this.autorizado(
      'pacientes', 'registrar', this.mensaje
    )) return;

    documento = documento.trim();
    nombre = nombre.trim();

    if (
      !documento ||
      documento.length > 30 ||
      !nombre ||
      nombre.length > 120 ||
      !Number.isInteger(edad) ||
      edad < 0 ||
      edad > 130
    ) {
      this.publicarResultado('registrarPaciente', 'advertencia', 'Ingrese un documento, nombre y edad válidos.', this.mensaje);
      return;
    }

    this.http.post<PacienteApi>(
      this.apiPacientes,
      {
        documento,
        nombre_completo: nombre,
        edad
      }
    ).subscribe({
      next: () => {
        this.publicarResultado('registrarPaciente', 'exito', 'Paciente registrado correctamente en PostgreSQL.', this.mensaje);
        this.cargarPacientesDesdeApi();
      },
      error: error =>
        this.publicarResultado('registrarPaciente', 'error', this.mensajeError(error), this.mensaje)
    });
  }

  actualizarPaciente(
    documento: string,
    nuevoNombre: string,
    nuevaEdad: number
  ): void {
    if (!this.autorizado(
      'pacientes', 'actualizar', this.mensaje
    )) return;

    documento = documento.trim();
    nuevoNombre = nuevoNombre.trim();

    if (
      !documento ||
      !nuevoNombre ||
      nuevoNombre.length > 120 ||
      !Number.isInteger(nuevaEdad) ||
      nuevaEdad < 0 ||
      nuevaEdad > 130
    ) {
      this.publicarResultado('actualizarPaciente', 'advertencia', 'Ingrese datos válidos para actualizar.', this.mensaje);
      return;
    }

    this.http.put<{
      mensaje: string;
      paciente: PacienteApi;
    }>(
      `${this.apiPacientes}/${encodeURIComponent(documento)}`,
      {
        nombre_completo: nuevoNombre,
        edad: nuevaEdad
      }
    ).subscribe({
      next: respuesta => {
        this.resultadoBusqueda.set(
          this.convertirPaciente(respuesta.paciente)
        );
        this.publicarResultado('actualizarPaciente', 'exito', respuesta.mensaje, this.mensaje);
        this.cargarPacientesDesdeApi();
      },
      error: error =>
        this.publicarResultado('actualizarPaciente', 'error', this.mensajeError(error), this.mensaje)
    });
  }

  inactivarPaciente(documento: string): void {
    if (!this.autorizado(
      'pacientes', 'inactivar', this.mensaje
    )) return;

    documento = documento.trim();

    if (!documento) {
      this.publicarResultado('inactivarPaciente', 'advertencia', 'Ingrese el documento del paciente.', this.mensaje);
      return;
    }

    const tieneCama = this.camas().some(c =>
      c.estado === 'Ocupada' &&
      c.documentoPaciente === documento
    );

    const hospitalizado = this.hospitalizaciones().some(h =>
      h.documentoPaciente === documento &&
      h.estado === 'Activa'
    );

    if (tieneCama || hospitalizado) {
      this.publicarResultado('inactivarPaciente', 'advertencia', 'No puede inactivar un paciente con cama u hospitalización activa.', this.mensaje);
      return;
    }

    this.http.patch<{
      mensaje: string;
      paciente: PacienteApi;
    }>(
      `${this.apiPacientes}/${encodeURIComponent(documento)}/inactivar`,
      {}
    ).subscribe({
      next: respuesta => {
        this.resultadoBusqueda.set(
          this.convertirPaciente(respuesta.paciente)
        );
        this.publicarResultado('inactivarPaciente', 'exito', respuesta.mensaje, this.mensaje);
        this.cargarPacientesDesdeApi();
      },
      error: error =>
        this.publicarResultado('inactivarPaciente', 'error', this.mensajeError(error), this.mensaje)
    });
  }

  reactivarPaciente(documento: string): void {
    if (!this.autorizado(
      'pacientes', 'reactivar', this.mensaje
    )) return;

    documento = documento.trim();

    if (!documento) {
      this.publicarResultado('reactivarPaciente', 'advertencia', 'Ingrese el documento del paciente.', this.mensaje);
      return;
    }

    this.http.patch<{
      mensaje: string;
      paciente: PacienteApi;
    }>(
      `${this.apiPacientes}/${encodeURIComponent(documento)}/reactivar`,
      {}
    ).subscribe({
      next: respuesta => {
        this.resultadoBusqueda.set(
          this.convertirPaciente(respuesta.paciente)
        );
        this.publicarResultado('reactivarPaciente', 'exito', respuesta.mensaje, this.mensaje);
        this.cargarPacientesDesdeApi();
      },
      error: error =>
        this.publicarResultado('reactivarPaciente', 'error', this.mensajeError(error), this.mensaje)
    });
  }

  // ==========================================
  // CAMAS HOSPITALARIAS
  // ==========================================

  private convertirCama(c: CamaApi): Cama {
    return {
      idCama: c.id_cama,
      numero: c.numero_cama ?? c.numeroCama ?? '',
      habitacion: c.habitacion ?? 'Sin asignar',
      area: c.area ?? 'Sin asignar',
      estado: c.estado,
      documentoPaciente: c.documentoPaciente ?? null
    };
  }

  cargarCamasDesdeApi(): void {
    if (!this.puedeAcceder('camas')) return;

    this.http.get<CamaApi[]>(
      this.apiCamas
    ).subscribe({
      next: datos => {
        this.camas.set(datos.map(c => this.convertirCama(c)));
        this.sincronizarCamasHospitalizaciones();
      },
      error: error =>
        this.mensajeCamas.set(this.mensajeError(error))
    });
  }

  cargarCamas(): Cama[] {
    this.cargarCamasDesdeApi();
    return this.camas();
  }

  guardarCamas(): void {
    this.cargarCamasDesdeApi();
  }

  registrarCama(numero: string, area: string): void {
    if (!this.autorizado(
      'camas', 'registrar', this.mensajeCamas
    )) return;

    if (this.cuposCamas() === 0) {
      this.publicarResultado('registrarCama', 'advertencia', 'Se alcanzó el límite máximo de 50 camas.', this.mensajeCamas);
      return;
    }
    numero = numero.trim();
    area = area.trim();

    if (!numero || !area) {
      this.publicarResultado('registrarCama', 'advertencia', 'Ingrese el número y el área de la cama.', this.mensajeCamas);
      return;
    }

    if (this.camas().some(c => c.numero === numero)) {
      this.publicarResultado('registrarCama', 'advertencia', 'Ya existe una cama con ese número.', this.mensajeCamas);
      return;
    }

    this.http.post<CamaApi>(
      this.apiCamas,
      {
        numero_cama: numero,
        habitacion: 'Sin asignar',
        area,
        estado: 'Disponible'
      }
    ).subscribe({
      next: () => {
        this.publicarResultado('registrarCama', 'exito', 'Cama registrada correctamente.', this.mensajeCamas);
        this.cargarCamasDesdeApi();
      },
      error: error =>
        this.publicarResultado('registrarCama', 'error', this.mensajeError(error), this.mensajeCamas)
    });
  }

  asignarCama(numero: string, documento: string): void {
    if (!this.autorizado(
      'camas', 'asignar', this.mensajeCamas
    )) return;

    documento = documento.trim();

    if (!documento) {
      this.publicarResultado('asignarCama' + ':' + numero, 'advertencia', 'Ingrese el documento del paciente.', this.mensajeCamas);
      return;
    }

    const paciente = this.pacientes().find(
      p => p.documento === documento
    );

    if (!paciente || !paciente.activo) {
      this.publicarResultado('asignarCama' + ':' + numero, 'advertencia', 'El paciente no existe o está inactivo.', this.mensajeCamas);
      return;
    }

    const cama = this.camas().find(c => c.numero === numero && c.estado === 'Disponible');
    if (!cama?.idCama) {
      this.publicarResultado('asignarCama:' + numero, 'advertencia', 'Cama no disponible.', this.mensajeCamas);
      return;
    }
    const motivo = window.prompt('Ingrese el motivo o diagnóstico de hospitalización:')?.trim();
    if (!motivo) return;
    this.crearIngreso(documento, cama.idCama, motivo, 'asignarCama:' + numero, this.mensajeCamas);
  }

  liberarCama(numero: string): void {
    if (!this.autorizado('camas', 'liberar', this.mensajeCamas)) return;
    const cama = this.camas().find(c => c.numero === numero);
    const ingreso = this.hospitalizaciones().find(h => h.idCama === cama?.idCama && h.estado === 'Activa');
    if (!ingreso) {
      this.publicarResultado('liberarCama:' + numero, 'advertencia', 'No se encontró una hospitalización activa. Revise el registro.', this.mensajeCamas);
      return;
    }
    if (!this.autorizado('hospitalizaciones', 'alta', this.mensajeCamas)) return;
    this.finalizarIngreso(ingreso.id, 'liberarCama:' + numero, this.mensajeCamas);
  }

  cambiarEstadoCama(numero: string, nuevoEstado: EstadoCama): void {
    if (!this.autorizado('camas', 'actualizar', this.mensajeCamas)) return;
    const cama = this.camas().find(c => c.numero === numero);
    if (!cama?.idCama || cama.estado !== 'Limpieza' || nuevoEstado !== 'Disponible') return;
    this.http.patch<CamaApi>(`${this.apiCamas}/${cama.idCama}/estado`, { estado: nuevoEstado }).subscribe({
      next: () => {
        this.publicarResultado('cambiarEstadoCama:' + numero, 'exito', 'Cama disponible.', this.mensajeCamas);
        this.cargarCamasDesdeApi();
      },
      error: error => this.publicarResultado('cambiarEstadoCama:' + numero, 'error', this.mensajeError(error), this.mensajeCamas)
    });
  }

  private sincronizarCamasHospitalizaciones(): void {
    const camas = this.camas();
    const ingresos = this.hospitalizaciones();
    this.hospitalizaciones.set(ingresos.map(h => ({ ...h, numeroCama: camas.find(c => c.idCama === h.idCama)?.numero ?? h.numeroCama })));
    this.camas.set(camas.map(c => ({ ...c, documentoPaciente: c.estado === 'Ocupada' ? ingresos.find(h => h.idCama === c.idCama && h.estado === 'Activa')?.documentoPaciente ?? c.documentoPaciente : null })));
  }

  private convertirHospitalizacion(h: HospitalizacionApi): Hospitalizacion {
    const fecha = (valor: string) => new Date(valor).toLocaleString('es-CO', { timeZone: 'America/Bogota' });
    return {
      id: h.id_hospitalizacion,
      idCama: h.id_cama,
      documentoPaciente: h.documento_paciente,
      numeroCama: this.camas().find(c => c.idCama === h.id_cama)?.numero ?? String(h.id_cama),
      motivo: h.diagnostico,
      observaciones: h.observaciones,
      fechaIngreso: fecha(h.fecha_ingreso),
      fechaAlta: h.fecha_alta ? fecha(h.fecha_alta) : null,
      estado: h.estado
    };
  }

  cargarHospitalizacionesDesdeApi(): void {
    if (!this.puedeAcceder('hospitalizaciones')) return;
    this.http.get<HospitalizacionApi[]>(this.apiHospitalizaciones).subscribe({
      next: datos => {
        this.hospitalizaciones.set(datos.map(h => this.convertirHospitalizacion(h)));
        this.sincronizarCamasHospitalizaciones();
      },
      error: error => this.mensajeHospitalizaciones.set(this.mensajeError(error))
    });
  }

  cargarHospitalizaciones(): Hospitalizacion[] {
    this.cargarHospitalizacionesDesdeApi();
    return this.hospitalizaciones();
  }

  guardarHospitalizaciones(): void { this.cargarHospitalizacionesDesdeApi(); }

  private crearIngreso(documento: string, idCama: number, motivo: string, clave: string, mensaje: typeof this.mensajeCamas): void {
    if (!this.autorizado('hospitalizaciones', 'registrar', mensaje)) return;
    this.http.post<HospitalizacionApi>(this.apiHospitalizaciones, {
      documento_paciente: documento, id_cama: idCama, diagnostico: motivo, observaciones: null
    }).subscribe({
      next: () => {
        this.publicarResultado(clave, 'exito', 'Hospitalización registrada y cama asignada.', mensaje);
        this.cargarHospitalizacionesDesdeApi();
        this.cargarCamasDesdeApi();
      },
      error: error => this.publicarResultado(clave, 'error', this.mensajeError(error), mensaje)
    });
  }

  registrarHospitalizacion(documento: string, motivo: string): void {
    if (!this.autorizado('hospitalizaciones', 'registrar', this.mensajeHospitalizaciones)) return;
    documento = documento.trim(); motivo = motivo.trim();
    const clave = 'registrarHospitalizacion';
    if (!documento || !motivo || !this.pacientes().some(p => p.documento === documento && p.activo)) {
      this.publicarResultado(clave, 'advertencia', 'Ingrese un paciente activo y el motivo.', this.mensajeHospitalizaciones);
      return;
    }
    if (this.hospitalizaciones().some(h => h.documentoPaciente === documento && h.estado === 'Activa')) {
      this.publicarResultado(clave, 'advertencia', 'El paciente ya tiene una hospitalización activa.', this.mensajeHospitalizaciones);
      return;
    }
    const disponibles = this.camas().filter(c => c.estado === 'Disponible');
    const numero = window.prompt('Ingrese el número de cama disponible: ' + disponibles.map(c => c.numero).join(', '))?.trim();
    if (!numero) return;
    const cama = disponibles.find(c => c.numero === numero);
    if (!cama?.idCama) {
      this.publicarResultado(clave, 'advertencia', 'Seleccione una cama disponible.', this.mensajeHospitalizaciones);
      return;
    }
    this.crearIngreso(documento, cama.idCama, motivo, clave, this.mensajeHospitalizaciones);
  }

  private finalizarIngreso(id: number, clave: string, mensaje: typeof this.mensajeCamas): void {
    const motivo = window.prompt('Ingrese el motivo del alta médica:')?.trim();
    if (!motivo) return;
    this.http.patch<HospitalizacionApi>(`${this.apiHospitalizaciones}/${id}/alta`, { motivo_alta: motivo }).subscribe({
      next: () => {
        this.publicarResultado(clave, 'exito', 'Alta registrada correctamente.', mensaje);
        this.cargarHospitalizacionesDesdeApi();
        this.cargarCamasDesdeApi();
      },
      error: error => this.publicarResultado(clave, 'error', this.mensajeError(error), mensaje)
    });
  }

  registrarAlta(id: number): void {
    if (!this.autorizado('hospitalizaciones', 'alta', this.mensajeHospitalizaciones)) return;
    if (!this.hospitalizaciones().some(h => h.id === id && h.estado === 'Activa')) return;
    this.finalizarIngreso(id, 'registrarAlta:' + id, this.mensajeHospitalizaciones);
  }

  // ==========================================
  // TRIAJE
  // ==========================================

  private convertirTriaje(t: TriajeApi): Triaje {
    const prioridades: PrioridadTriaje[] = [
      'Rojo', 'Naranja', 'Amarillo', 'Verde', 'Azul'
    ];
    return {
      id: t.id,
      documentoPaciente: t.documento_paciente,
      motivoConsulta: t.motivo_consulta,
      prioridad: prioridades[t.nivel - 1],
      temperatura: t.temperatura,
      frecuenciaCardiaca: t.frecuencia_cardiaca,
      saturacionOxigeno: t.saturacion_oxigeno,
      fecha: new Date(t.fecha_registro).toLocaleString('es-CO', {
        timeZone: 'America/Bogota'
      })
    };
  }

  cargarTriajesDesdeApi(): void {
    if (!this.puedeAcceder('triaje')) return;

    this.http.get<TriajeApi[]>(
      this.apiTriajes
    ).subscribe({
      next: datos => this.triajes.set(
        datos.map(t => this.convertirTriaje(t))
      ),
      error: error =>
        this.mensajeTriaje.set(this.mensajeError(error))
    });
  }

  cargarTriajes(): Triaje[] {
    this.cargarTriajesDesdeApi();
    return this.triajes();
  }

  guardarTriajes(): void {
    this.cargarTriajesDesdeApi();
  }

  registrarTriaje(
    documento: string,
    motivo: string,
    prioridad: string,
    temperatura: number,
    frecuencia: number,
    saturacion: number
  ): void {
    if (!this.autorizado(
      'triaje', 'registrar', this.mensajeTriaje
    )) return;

    documento = documento.trim();
    motivo = motivo.trim();

    const paciente = this.pacientes().find(
      p => p.documento === documento && p.activo
    );

    if (!paciente) {
      this.publicarResultado('registrarTriaje', 'advertencia', 'El paciente no existe o está inactivo.', this.mensajeTriaje);
      return;
    }

    const prioridades: PrioridadTriaje[] = [
      'Rojo',
      'Naranja',
      'Amarillo',
      'Verde',
      'Azul'
    ];

    if (
      motivo.length < 3 || motivo.length > 1000 ||
      !prioridades.includes(prioridad as PrioridadTriaje)
    ) {
      this.publicarResultado('registrarTriaje', 'advertencia', 'Ingrese un motivo y una prioridad válida.', this.mensajeTriaje);
      return;
    }

    if (
      !Number.isFinite(temperatura) ||
      temperatura < 30 ||
      temperatura > 45 ||
      !Number.isInteger(frecuencia) ||
      frecuencia < 20 ||
      frecuencia > 250 ||
      !Number.isInteger(saturacion) ||
      saturacion < 50 ||
      saturacion > 100
    ) {
      this.publicarResultado('registrarTriaje', 'advertencia', 'Revise los valores de los signos vitales ingresados.', this.mensajeTriaje);
      return;
    }

    this.http.post<TriajeApi>(
      this.apiTriajes,
      {
        documento_paciente: documento,
        motivo_consulta: motivo,
        nivel: prioridades.indexOf(prioridad as PrioridadTriaje) + 1,
        temperatura,
        frecuencia_cardiaca: frecuencia,
        saturacion_oxigeno: saturacion,
        observaciones: ''
      }
    ).subscribe({
      next: () => {
        this.publicarResultado('registrarTriaje', 'exito', 'Triage registrado correctamente en PostgreSQL.', this.mensajeTriaje);
        this.cargarTriajesDesdeApi();
      },
      error: error =>
        this.publicarResultado('registrarTriaje', 'error', this.mensajeError(error), this.mensajeTriaje)
    });
  }

  // ==========================================
  // SIGNOS VITALES
  // ==========================================

  private convertirSignosVitales(
    s: SignosVitalesApi
  ): SignosVitales {
    return {
      id: s.id ?? s.idSignosVitales,
      documentoPaciente: s.documento_paciente ?? s.documentoPaciente,
      presionSistolica: s.presion_sistolica ?? s.presionSistolica,
      presionDiastolica: s.presion_diastolica ?? s.presionDiastolica,
      temperatura: s.temperatura,
      frecuenciaCardiaca: s.frecuencia_cardiaca ?? s.frecuenciaCardiaca,
      frecuenciaRespiratoria: s.frecuencia_respiratoria ?? s.frecuenciaRespiratoria,
      saturacionOxigeno: s.saturacion_oxigeno ?? s.saturacionOxigeno,
      fecha: (s.fecha_registro ?? s.fecha) ? new Date(s.fecha_registro ?? s.fecha).toLocaleString('es-CO', { timeZone: 'America/Bogota' }) : ''
    };
  }

  cargarSignosVitalesDesdeApi(): void {
    if (!this.puedeAcceder('signos')) return;

    this.http.get<SignosVitalesApi[]>(
      this.apiSignosVitales
    ).subscribe({
      next: datos => this.signosVitales.set(
        datos.map(s => this.convertirSignosVitales(s))
      ),
      error: error =>
        this.mensajeSignosVitales.set(
          this.mensajeError(error)
        )
    });
  }

  cargarSignosVitales(): SignosVitales[] {
    this.cargarSignosVitalesDesdeApi();
    return this.signosVitales();
  }

  guardarSignosVitales(): void {
    this.cargarSignosVitalesDesdeApi();
  }

  registrarSignosVitales(
    documento: string,
    sistolica: number,
    diastolica: number,
    temperatura: number,
    frecuenciaCardiaca: number,
    frecuenciaRespiratoria: number,
    saturacion: number
  ): void {
    if (!this.autorizado(
      'signos', 'registrar', this.mensajeSignosVitales
    )) return;

    documento = documento.trim();

    const paciente = this.pacientes().find(
      p => p.documento === documento && p.activo
    );

    if (!paciente) {
      this.publicarResultado('registrarSignosVitales', 'advertencia', 'El paciente no existe o está inactivo.', this.mensajeSignosVitales);
      return;
    }

    if (!this.hospitalizaciones().some(h =>
      h.documentoPaciente === documento &&
      h.estado === 'Activa'
    )) {
      this.publicarResultado('registrarSignosVitales', 'advertencia', 'El paciente debe tener una hospitalización activa.', this.mensajeSignosVitales);
      return;
    }

    if (
      !Number.isInteger(sistolica) ||
      sistolica < 50 ||
      sistolica > 250 ||
      !Number.isInteger(diastolica) ||
      diastolica < 30 ||
      diastolica > 150 ||
      diastolica >= sistolica ||
      !Number.isFinite(temperatura) ||
      temperatura < 30 ||
      temperatura > 45 ||
      !Number.isInteger(frecuenciaCardiaca) ||
      frecuenciaCardiaca < 20 ||
      frecuenciaCardiaca > 250 ||
      !Number.isInteger(frecuenciaRespiratoria) ||
      frecuenciaRespiratoria < 5 ||
      frecuenciaRespiratoria > 60 ||
      !Number.isInteger(saturacion) ||
      saturacion < 50 ||
      saturacion > 100
    ) {
      this.publicarResultado('registrarSignosVitales', 'advertencia', 'Revise los valores de los signos vitales ingresados.', this.mensajeSignosVitales);
      return;
    }

    this.http.post<SignosVitalesApi>(
      this.apiSignosVitales,
      {
        documentoPaciente: documento,
        presionSistolica: sistolica,
        presionDiastolica: diastolica,
        temperatura,
        frecuenciaCardiaca,
        frecuenciaRespiratoria,
        saturacionOxigeno: saturacion
      }
    ).subscribe({
      next: () => {
        this.publicarResultado('registrarSignosVitales', 'exito', 'Signos vitales registrados correctamente en PostgreSQL.', this.mensajeSignosVitales);
        this.cargarSignosVitalesDesdeApi();
      },
      error: error =>
        this.publicarResultado('registrarSignosVitales', 'error', this.mensajeError(error), this.mensajeSignosVitales)
    });
  }

  // ==========================================
  // MEDICAMENTOS
  // ==========================================

  private convertirMedicamento(m: MedicamentoApi): Medicamento {
    const fecha = (valor: string) => new Date(valor).toLocaleString('es-CO', {
      timeZone: 'America/Bogota'
    });
    return {
      id: m.id_medicamento,
      documentoPaciente: m.documento_paciente,
      nombre: m.nombre,
      dosis: m.dosis,
      viaAdministracion: m.via_administracion ?? 'Sin registrar',
      frecuencia: m.frecuencia,
      observaciones: m.observaciones ?? '',
      fechaRegistro: fecha(m.fecha_registro),
      fechaAdministracion: m.fecha_administracion ? fecha(m.fecha_administracion) : null,
      fechaVencimiento: m.fecha_vencimiento ?? null,
      estado: m.estado
    };
  }

  cargarMedicamentosDesdeApi(): void {
    if (!this.puedeAcceder('medicamentos')) return;

    this.http.get<MedicamentoApi[]>(
      this.apiMedicamentos
    ).subscribe({
      next: datos => this.medicamentos.set(
        datos.map(m => this.convertirMedicamento(m))
      ),
      error: error =>
        this.mensajeMedicamentos.set(
          this.mensajeError(error)
        )
    });
  }

  cargarMedicamentos(): Medicamento[] {
    this.cargarMedicamentosDesdeApi();
    return this.medicamentos();
  }

  guardarMedicamentos(): void {
    this.cargarMedicamentosDesdeApi();
  }

  registrarMedicamento(
    documento: string,
    nombre: string,
    dosis: string,
    viaAdministracion: string,
    frecuencia: string,
    observaciones: string,
    fechaVencimiento: string
  ): void {
    if (!this.autorizado(
      'medicamentos',
      'registrar',
      this.mensajeMedicamentos
    )) return;

    documento = documento.trim();
    nombre = nombre.trim();
    dosis = dosis.trim();
    viaAdministracion = viaAdministracion.trim();
    frecuencia = frecuencia.trim();
    observaciones = observaciones.trim();

    if (
      !documento ||
      !nombre ||
      !dosis ||
      !viaAdministracion ||
      !frecuencia || !fechaVencimiento
    ) {
      this.publicarResultado('registrarMedicamento', 'advertencia', 'Complete todos los campos obligatorios del medicamento.', this.mensajeMedicamentos);
      return;
    }

    const paciente = this.pacientes().find(
      p => p.documento === documento && p.activo
    );

    if (!paciente) {
      this.publicarResultado('registrarMedicamento', 'advertencia', 'El paciente no existe o está inactivo.', this.mensajeMedicamentos);
      return;
    }

    if (!this.hospitalizaciones().some(h =>
      h.documentoPaciente === documento &&
      h.estado === 'Activa'
    )) {
      this.publicarResultado('registrarMedicamento', 'advertencia', 'El paciente debe tener una hospitalización activa para registrar medicamentos.', this.mensajeMedicamentos);
      return;
    }

    this.http.post<MedicamentoApi>(
      this.apiMedicamentos,
      {
        documento_paciente: documento,
        nombre,
        dosis,
        via_administracion: viaAdministracion,
        frecuencia,
        observaciones,
        fecha_vencimiento: fechaVencimiento
      }
    ).subscribe({
      next: () => {
        this.publicarResultado('registrarMedicamento', 'exito', 'Medicamento registrado correctamente en PostgreSQL.', this.mensajeMedicamentos);
        this.cargarMedicamentosDesdeApi();
      },
      error: error =>
        this.publicarResultado('registrarMedicamento', 'error', this.mensajeError(error), this.mensajeMedicamentos)
    });
  }

  hoyMedicamentos(): string {
    const f = this.fechaHoraActual();
    return `${f.getFullYear()}-${String(f.getMonth()+1).padStart(2,'0')}-${String(f.getDate()).padStart(2,'0')}`;
  }

  estadoVencimiento(fecha: string | null): string {
    if (!fecha) return 'Sin fecha';
    const dias = (Date.parse(fecha) - Date.parse(this.hoyMedicamentos())) / 86400000;
    return dias < 0 ? 'Vencido' : dias <= 30 ? 'Próximo a vencer' : 'Vigente';
  }

  puedeAdministrarFecha(fecha: string | null): boolean {
    return !!fecha && fecha >= this.hoyMedicamentos();
  }

  administrarMedicamento(id: number): void {
    if (!this.autorizado(
      'medicamentos',
      'administrar',
      this.mensajeMedicamentos
    )) return;

    const medicamento = this.medicamentos().find(
      m => m.id === id
    );

    if (!medicamento) {
      this.publicarResultado('administrarMedicamento' + ':' + id, 'advertencia', 'El medicamento no existe.', this.mensajeMedicamentos);
      return;
    }

    if (!this.puedeAdministrarFecha(medicamento.fechaVencimiento)) {
      this.publicarResultado('administrarMedicamento' + ':' + id, 'advertencia', 'Medicamento vencido o sin fecha de vencimiento.', this.mensajeMedicamentos);
      return;
    }

    if (medicamento.estado !== 'Pendiente') {
      this.publicarResultado('administrarMedicamento' + ':' + id, 'advertencia', 'Este medicamento ya no está pendiente de administración.', this.mensajeMedicamentos);
      return;
    }

    if (!this.hospitalizaciones().some(h =>
      h.documentoPaciente === medicamento.documentoPaciente &&
      h.estado === 'Activa'
    )) {
      this.publicarResultado('administrarMedicamento' + ':' + id, 'advertencia', 'No se puede registrar la administración sin una hospitalización activa.', this.mensajeMedicamentos);
      return;
    }

    this.http.patch<{
      mensaje: string;
      medicamento: MedicamentoApi;
    }>(
      `${this.apiMedicamentos}/${id}/administrar`,
      {}
    ).subscribe({
      next: respuesta => {
        this.publicarResultado('administrarMedicamento' + ':' + id, 'exito', 'Medicamento marcado como administrado en PostgreSQL.', this.mensajeMedicamentos);
        this.cargarMedicamentosDesdeApi();
      },
      error: error =>
        this.publicarResultado('administrarMedicamento' + ':' + id, 'error', this.mensajeError(error), this.mensajeMedicamentos)
    });
  }

  // ==========================================
  // GESTIÓN DE USUARIOS
  // EXCLUSIVA DEL ADMINISTRADOR
  // ==========================================

  cargarUsuariosDesdeApi(silencioso = false): void {
    if (!this.sesionIniciada() || !this.esAdministrador()) return;
    const version = ++this.versionUsuarios;
    this.consultandoSolicitudes = true;
    this.http.get<unknown[]>(this.apiUsuarios).subscribe({
      next: datos => {
        if (version !== this.versionUsuarios) return;
        this.consultandoSolicitudes = false;
        if (this.sesionIniciada() && this.esAdministrador()) this.usuarios.set(datos.map(d => this.normalizarUsuario(d)).filter((u): u is UsuarioSGH => u !== undefined));
      },
      error: error => {
        if (version !== this.versionUsuarios) return;
        this.consultandoSolicitudes = false;
        if (!silencioso) this.mensajeUsuarios.set(this.mensajeError(error));
      }
    });
  }

  registrarUsuario(
    nombreCompleto: string,
    nombreUsuario: string,
    contrasena: string,
    rol: string
  ): void {
    if (!this.autorizado(
      'usuarios',
      'registrar',
      this.mensajeUsuarios
    )) return;

    nombreCompleto = nombreCompleto.trim();
    nombreUsuario = nombreUsuario.trim();

    const rolesValidos = [
      'Administrador',
      'Médico',
      'Enfermería',
      'Recepción'
    ];

    if (
      !nombreCompleto ||
      !nombreUsuario ||
      !contrasena.trim() || contrasena.length < 4 || contrasena.length > 128 ||
      !rolesValidos.includes(rol)
    ) {
      this.publicarResultado('registrarUsuario', 'advertencia', 'Completa todos los campos. La contraseña debe tener entre 4 y 128 caracteres.', this.mensajeUsuarios);
      return;
    }

    this.http.post<RespuestaMensaje>(
      this.apiUsuarios,
      {
        nombre_completo: nombreCompleto,
        usuario: nombreUsuario,
        contrasena,
        rol
      }
    ).subscribe({
      next: respuesta => {
        this.publicarResultado('registrarUsuario', 'exito', respuesta.mensaje ??
          'Usuario creado correctamente.', this.mensajeUsuarios);
        this.cargarUsuariosDesdeApi();
      },
      error: error =>
        this.publicarResultado('registrarUsuario', 'error', this.mensajeError(error), this.mensajeUsuarios)
    });
  }

  menuUsuarioAbierto = signal<number | null>(null);
  eliminandoUsuario = signal(false);
  usuarioPorEliminar = signal<UsuarioSGH | null>(null);

  alternarMenuUsuario(id: number): void {
    this.menuUsuarioAbierto.update(actual => actual === id ? null : id);
  }

  eliminarUsuario(usuario: UsuarioSGH): void {
    this.menuUsuarioAbierto.set(null);
    if (!this.autorizado('usuarios', 'gestionarUsuarios', this.mensajeUsuarios) ||
        this.eliminandoUsuario() || usuario.rol === 'Administrador' ||
        usuario.nombreUsuario === this.usuarioActual()) return;
    this.usuarioPorEliminar.set(usuario);
  }

  cancelarEliminarUsuario(): void {
    this.usuarioPorEliminar.set(null);
  }

  confirmarEliminarUsuario(): void {
    const usuario = this.usuarioPorEliminar();
    if (!usuario || !this.autorizado('usuarios', 'gestionarUsuarios', this.mensajeUsuarios) ||
        this.eliminandoUsuario() || usuario.rol === 'Administrador' ||
        usuario.nombreUsuario === this.usuarioActual()) return;
    this.usuarioPorEliminar.set(null);

    this.eliminandoUsuario.set(true);
    this.versionUsuarios++;
    this.consultandoSolicitudes = false;
    this.http.delete<RespuestaMensaje>(`${this.apiUsuarios}/${usuario.idUsuario}`).subscribe({
      next: respuesta => {
        this.eliminandoUsuario.set(false);
        this.usuarios.update(datos => datos.filter(u => u.idUsuario !== usuario.idUsuario));
        this.publicarResultado('confirmarEliminarUsuario', 'exito', respuesta.mensaje ?? 'Usuario eliminado correctamente.', this.mensajeUsuarios);
        this.cargarUsuariosDesdeApi(true);
      },
      error: error => {
        this.eliminandoUsuario.set(false);
        this.publicarResultado('confirmarEliminarUsuario', 'error', this.mensajeError(error), this.mensajeUsuarios);
      }
    });
  }

  cambiarEstadoUsuario(
    idUsuario: number,
    activo: boolean
  ): void {
    if (!this.autorizado(
      'usuarios',
      'gestionarUsuarios',
      this.mensajeUsuarios
    )) return;

    if (this.gestionandoUsuario() || this.eliminandoUsuario()) return;
    this.gestionandoUsuario.set(true);
    this.versionUsuarios++;
    this.consultandoSolicitudes = false;
    this.http.patch<RespuestaMensaje>(
      `${this.apiUsuarios}/${idUsuario}/${activo ? "reactivar" : "inactivar"}`,
      {}
    ).subscribe({
      next: respuesta => {
        this.gestionandoUsuario.set(false);
        this.usuarios.update(datos => datos.map(u => u.idUsuario === idUsuario ? { ...u, activo, solicitudPendiente: false } : u));
        this.publicarResultado('cambiarEstadoUsuario' + ':' + idUsuario, 'exito', respuesta.mensaje ??
          (activo ? 'Usuario activado correctamente.' : 'Usuario desactivado correctamente.'), this.mensajeUsuarios);
        this.cargarUsuariosDesdeApi();
      },
      error: error => {
        this.gestionandoUsuario.set(false);
        this.publicarResultado('cambiarEstadoUsuario' + ':' + idUsuario, 'error', this.mensajeError(error), this.mensajeUsuarios);
      }
    });
  }

  cambiarRolUsuario(
    idUsuario: number,
    rol: string
  ): void {
    if (!this.autorizado(
      'usuarios',
      'gestionarUsuarios',
      this.mensajeUsuarios
    )) return;

    const rolesValidos = [
      'Administrador',
      'Médico',
      'Enfermería',
      'Recepción'
    ];

    if (!rolesValidos.includes(rol)) {
      this.publicarResultado('cambiarRolUsuario' + ':' + idUsuario, 'advertencia', 'Selecciona un rol válido.', this.mensajeUsuarios);
      return;
    }

    this.http.patch<RespuestaMensaje>(
      `${this.apiUsuarios}/${idUsuario}/rol`,
      { rol }
    ).subscribe({
      next: respuesta => {
        this.publicarResultado('cambiarRolUsuario' + ':' + idUsuario, 'exito', respuesta.mensaje ??
          'Rol actualizado correctamente.', this.mensajeUsuarios);
        this.cargarUsuariosDesdeApi();
      },
      error: error =>
        this.publicarResultado('cambiarRolUsuario' + ':' + idUsuario, 'error', this.mensajeError(error), this.mensajeUsuarios)
    });
  }

  cambiarContrasenaUsuario(
    idUsuario: number,
    contrasena: string
  ): void {
    if (!this.autorizado(
      'usuarios',
      'gestionarUsuarios',
      this.mensajeUsuarios
    )) return;

    if (!contrasena.trim() || contrasena.length < 4 || contrasena.length > 128) {
      this.publicarResultado('cambiarContrasenaUsuario' + ':' + idUsuario, 'advertencia', 'La nueva contraseña debe tener entre 4 y 128 caracteres.', this.mensajeUsuarios);
      return;
    }

    this.http.put<RespuestaMensaje>(
      `${this.apiUsuarios}/${idUsuario}/contrasena`,
      { nueva_contrasena: contrasena }
    ).subscribe({
      next: respuesta => {
        this.publicarResultado('cambiarContrasenaUsuario' + ':' + idUsuario, 'exito', respuesta.mensaje ??
          'Contraseña actualizada correctamente.', this.mensajeUsuarios);
      },
      error: error =>
        this.publicarResultado('cambiarContrasenaUsuario' + ':' + idUsuario, 'error', this.mensajeError(error), this.mensajeUsuarios)
    });
  }

  // ==========================================
  // FUNCIONES AUXILIARES
  // ==========================================

  obtenerNombrePaciente(documento: string): string {
    return this.pacientes().find(
      p => p.documento === documento
    )?.nombre ?? 'Paciente no encontrado';
  }
}
