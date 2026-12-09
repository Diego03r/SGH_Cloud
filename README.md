# SGH Cloud — Sistema de Gestión de Hospitalización

## 1. Descripción del proyecto

SGH Cloud es un sistema web de gestión hospitalaria desarrollado como proyecto académico, orientado a centralizar la administración de pacientes, camas hospitalarias, hospitalizaciones, triage, signos vitales, medicamentos y usuarios.

El sistema implementa una arquitectura de microservicios, permitiendo separar las responsabilidades de cada módulo y facilitar su mantenimiento y escalabilidad.

## 2. Autor

- **Estudiante:** Diego Alejandro Rodríguez Moncada.
- **Institución:** Politécnico Internacional.
- **Proyecto:** Sistema de Gestión de Hospitalización — SGH Cloud.
- **Versión:** 1.0.0.
- **Año:** 2026.

## 3. Tecnologías utilizadas

- Angular.
- TypeScript.
- HTML y CSS.
- Python.
- FastAPI.
- PostgreSQL 17.
- Docker.
- Docker Compose.
- JWT con RSA (RS256).
- Argon2.
- Swagger / OpenAPI.
- Git y GitHub.

## 4. Arquitectura del sistema

El frontend desarrollado en Angular se comunica con una API pública centralizada, encargada de gestionar la autenticación y dirigir las solicitudes hacia los microservicios correspondientes.

Los microservicios utilizan PostgreSQL para almacenar la información de manera persistente.

| Componente | Puerto local |
|---|---|
| Frontend Angular | 4200 |
| API pública | 8000 |
| Pacientes | 8001 |
| Camas hospitalarias | 8002 |
| Medicamentos | 8003 |
| Hospitalizaciones | 8004 |
| Triage | 8005 |
| Signos vitales | 8006 |
| PostgreSQL | 5432 |

## 5. Funcionalidades

### Panel principal

- Resumen general del hospital.
- Indicadores de pacientes.
- Disponibilidad de camas.
- Hospitalizaciones activas.
- Altas médicas.
- Resumen de medicamentos.
- Fecha y hora local.

### Gestión de pacientes

- Registro de pacientes.
- Búsqueda por documento.
- Actualización de información.
- Activación e inactivación.

### Camas hospitalarias

- Registro de camas.
- Clasificación por área hospitalaria.
- Asignación de camas.
- Liberación de camas.
- Control de disponibilidad y limpieza.

### Hospitalizaciones

- Registro de hospitalizaciones.
- Consulta de pacientes hospitalizados.
- Registro de altas médicas.
- Historial de hospitalizaciones.

### Triage hospitalario

- Registro de valoraciones.
- Clasificación de prioridades.
- Consulta de registros.

### Signos vitales

- Registro de signos vitales.
- Consulta del historial de pacientes.

### Medicamentos

- Registro de medicamentos.
- Control de dosis y frecuencia.
- Fecha de vencimiento.
- Registro de administración.
- Historial de medicamentos.

### Gestión de usuarios

- Creación de usuarios.
- Asignación y modificación de roles.
- Cambio de contraseñas.
- Activación y desactivación.
- Eliminación de usuarios.
- Control de permisos.

## 6. Seguridad

El sistema incorpora:

- Autenticación mediante JWT.
- Firma de tokens mediante RSA y RS256.
- Protección de contraseñas mediante Argon2.
- Expiración de sesiones.
- Validación de usuarios activos.
- Invalidación de sesiones por cambios de credenciales.
- Control de acceso basado en roles.
- Preguntas de seguridad.
- Variables de entorno para proteger las credenciales.

### Roles disponibles

- Administrador.
- Médico.
- Enfermería.
- Recepción.

## 7. Requisitos de instalación

- Git.
- Node.js y npm compatibles con la versión de Angular del proyecto.
- Docker Desktop.
- Docker Compose.
- Python 3.
- Visual Studio Code (opcional).

## 8. Configuración inicial

Abrir una terminal en la carpeta principal del proyecto.

Instalar las dependencias del frontend:

```powershell
npm ci
```

Crear el archivo de configuración local:

```powershell
Copy-Item .env.example .env
```

Instalar las herramientas necesarias para generar las claves y el hash del administrador:

```powershell
python -m pip install cryptography "pwdlib[argon2]"
```

Generar el par de claves RSA:

```powershell
python -c "from pathlib import Path; from cryptography.hazmat.primitives.asymmetric import rsa; from cryptography.hazmat.primitives import serialization as s; p=Path('infrastructure/keys'); p.mkdir(parents=True,exist_ok=True); k=rsa.generate_private_key(public_exponent=65537,key_size=2048); (p/'private.pem').write_bytes(k.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.NoEncryption())); (p/'public.pem').write_bytes(k.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo))"
```

Este comando debe ejecutarse únicamente en una instalación nueva, ya que reemplaza las claves existentes.

Generar el hash de la contraseña del administrador:

```powershell
python -c "from getpass import getpass; from pwdlib import PasswordHash; print(PasswordHash.recommended().hash(getpass('Contrasena del administrador: ')))"
```

Completar el archivo `.env` con:

- Una contraseña segura para PostgreSQL.
- El hash generado para el administrador, entre comillas simples.
- La clave privada RSA.
- La clave pública RSA.

Las claves JWT deben almacenarse en una sola línea, utilizando `\n` para representar los saltos de línea y comillas simples alrededor del valor.

Para obtener las claves en ese formato:

```powershell
(Get-Content infrastructure/keys/private.pem) -join '\n'
```

```powershell
(Get-Content infrastructure/keys/public.pem) -join '\n'
```

No publicar el archivo `.env` ni las claves privadas.

## 9. Ejecución del backend

Iniciar Docker Desktop y ejecutar:

```powershell
docker compose up -d --build
```

Verificar el estado de los contenedores:

```powershell
docker compose ps
```

La API pública estará disponible en:

http://localhost:8000

Documentación interactiva Swagger:

http://localhost:8000/docs

## 10. Ejecución del frontend

Abrir otra terminal en la carpeta principal del proyecto y ejecutar:

```powershell
npm start
```

Ingresar desde el navegador:

http://localhost:4200

Iniciar sesión con el usuario administrador configurado en el archivo `.env` y la contraseña utilizada para generar su hash.

## 11. Detener el sistema

Para detener los contenedores sin eliminar la información almacenada:

```powershell
docker compose down
```

No utilizar la opción `-v` si se desea conservar la información de PostgreSQL.

## 12. Pruebas funcionales

Durante el desarrollo se realizaron pruebas de:

- Comunicación entre frontend y backend.
- Conexión con PostgreSQL.
- Persistencia de registros.
- Comunicación entre microservicios.
- Autenticación de usuarios.
- Creación y eliminación de usuarios.
- Modificación de roles.
- Cambio de contraseñas.
- Activación y desactivación de cuentas.
- Registro y administración de medicamentos.
- Hospitalizaciones y disponibilidad de camas.

## 13. Alcance académico

SGH Cloud es un prototipo académico desarrollado para demostrar la implementación de una arquitectura de microservicios aplicada a la gestión hospitalaria.

No constituye un sistema clínico certificado ni está autorizado para gestionar información médica real en ambientes de producción.

## 14. Estado del proyecto

Prototipo funcional en ambiente local, desarrollado mediante Angular, FastAPI, PostgreSQL y Docker Compose.

La instalación desde cero debe verificarse en un entorno independiente antes de considerar el proyecto listo para producción.