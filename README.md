# Blackboard UPCH Archiver

Herramienta de automatización para descargar y organizar materiales académicos desde **Blackboard Learn Ultra de la Universidad Peruana Cayetano Heredia (UPCH)**.

El programa inicia una sesión controlada de navegador, detecta los cursos del período configurado, recorre módulos, carpetas, secciones y subsecciones, y descarga los archivos disponibles manteniendo una estructura organizada por curso y contenido.

> [!IMPORTANT]
> Este proyecto fue desarrollado y probado específicamente con la estructura de Blackboard Ultra utilizada por la UPCH. No se garantiza compatibilidad inmediata con otras universidades o configuraciones de Blackboard.

## Funcionalidades

- Detección automática de cursos del período académico configurado.
- Compatibilidad con tarjetas de curso de Blackboard Ultra mediante `data-course-id`.
- Recorrido de secciones, módulos, carpetas y subsecciones anidadas.
- Descarga de archivos enlazados mediante rutas internas de Blackboard.
- Organización automática por curso y sección.
- Descarga incremental para evitar bajar nuevamente archivos ya registrados.
- Registro local de archivos procesados.
- Reutilización de la sesión iniciada sin guardar la contraseña en el código.
- Detección automática de una carpeta sincronizada con Google Drive para escritorio.
- Carpeta local de respaldo cuando Google Drive no está disponible.
- Modo de prueba para procesar un solo curso.
- Modo de diagnóstico para investigar contenido que Blackboard no permita descargar correctamente.
- Exclusión de apartados no académicos como Mensajes, Lista, Asistencia, Calificaciones y Herramientas.
- Compatibilidad con nombres de archivo y carpetas válidos en Windows.

## Estructura de salida

Los archivos se organizan de forma similar a esta:

```text
UPCH/
└── Blackboard/
    └── 2026/
        ├── CALCULO INTEGRAL PARA INGENIERIA/
        │   ├── Información del curso/
        │   │   ├── Sílabo.pdf
        │   │   └── Calendario de evaluaciones.pdf
        │   └── Material del Curso/
        │       └── Tópicos de Cálculo/
        │           ├── Tópicos de cálculo 2.pdf
        │           └── Tópicos de cálculo 3.pdf
        └── BASES DE DATOS I/
            ├── UNIDAD 1/
            └── UNIDAD 2/
```

## Requisitos

- Windows 10 u 11.
- Python 3 instalado.
- Conexión a Internet.
- Acceso autorizado a Blackboard UPCH.
- Cuenta activa de Blackboard.
- Google Drive para escritorio, solo si se desea sincronización automática.

No es necesario escribir la contraseña de Blackboard dentro del código.

## Instalación en Windows

### 1. Descargar el proyecto

Puedes clonar el repositorio:

```bash
git clone https://github.com/jjjmmamuel/Blackboard-UPCH-Archiver.git
cd Blackboard-UPCH-Archiver
```

También puedes descargarlo como ZIP desde GitHub y descomprimirlo.

### 2. Ejecutar el instalador

Haz doble clic en:

```text
instalar.bat
```

El instalador prepara el entorno virtual de Python e instala las dependencias necesarias.

### 3. Iniciar sesión

Ejecuta:

```text
ejecutar.bat
```

Se abrirá una ventana de navegador controlada por Playwright.

1. Inicia sesión en Blackboard con tu usuario y contraseña.
2. Completa cualquier validación adicional que solicite la universidad.
3. Cuando aparezca la página principal de Blackboard, vuelve a la consola.
4. Sigue las instrucciones mostradas.

La sesión se conserva localmente para futuras ejecuciones. La contraseña no se almacena en el repositorio.

## Probar primero con un solo curso

Antes de recorrer todos los cursos, se recomienda ejecutar:

```text
probar_un_curso.bat
```

Escribe una parte reconocible del nombre del curso, por ejemplo:

```text
CALCULO
```

Esto permite comprobar la descarga y la estructura de carpetas sin esperar a que termine todo el período académico.

## Descargar todos los cursos

Después de validar un curso, ejecuta:

```text
ejecutar.bat
```

El programa:

1. Abre Blackboard.
2. Detecta los cursos compatibles con el período configurado.
3. Recorre su contenido académico.
4. Descarga archivos nuevos.
5. Conserva los ya registrados.
6. Organiza el resultado por curso y sección.

## Ubicación de los archivos

Cuando se inicia el programa, la consola muestra una línea similar a:

```text
Carpeta de salida: G:\Mi unidad\UPCH\Blackboard\2026
```

Cuando Google Drive para escritorio está disponible, el programa intenta guardar los archivos dentro de `Mi unidad`.

En caso contrario, utiliza una carpeta local similar a:

```text
C:\Users\TU_USUARIO\Downloads\UPCH_Blackboard\2026
```

La ubicación puede revisarse o modificarse en `config.json`.

## Configuración

El repositorio incluye:

```text
config.example.json
```

La configuración local utilizada por cada usuario se guarda en:

```text
config.json
```

`config.json` no debe subirse a GitHub porque puede contener rutas y preferencias personales.

Entre los parámetros configurables se encuentran:

- URL de Blackboard.
- Período académico.
- Carpeta de salida.
- Límites de recorrido.
- Opciones de diagnóstico.
- Comportamiento del navegador.

## Migración desde una versión anterior

Para conservar sesión, historial y configuración al actualizar el proyecto, ejecuta:

```text
migrar_datos.bat
```

Después selecciona o arrastra la carpeta de la versión anterior cuando el programa lo solicite.

La migración está pensada para datos locales. Esos datos no forman parte del repositorio.

## Diagnóstico

Cuando algún módulo o archivo no se procese correctamente, ejecuta:

```text
diagnostico.bat
```

La herramienta puede generar información dentro de:

```text
diagnostics/
logs/
```

Estos directorios sirven para depuración y están excluidos del repositorio.

> [!WARNING]
> Nunca compartas `data/browser-profile`, ya que puede contener cookies y una sesión autenticada de Blackboard.

## Privacidad y seguridad

Los siguientes elementos están excluidos mediante `.gitignore`:

```text
.venv/
config.json
data/
logs/
diagnostics/
*.sqlite*
*.db
```

El proyecto no debe almacenar ni publicar:

- Usuario de Blackboard.
- Contraseña de Blackboard.
- Cookies de sesión.
- Perfil del navegador.
- Material académico descargado.
- Diagnósticos con información privada.
- Rutas personales del equipo.

Antes de cada publicación, verifica:

```bash
git status
```

## Archivos principales

```text
Blackboard-UPCH-Archiver/
├── blackboard_archiver/       # Código principal
├── tests/                     # Pruebas
├── main.py                    # Punto de entrada
├── instalar.bat               # Instalación en Windows
├── ejecutar.bat               # Ejecución completa
├── probar_un_curso.bat        # Prueba sobre un curso
├── diagnostico.bat            # Recolección de diagnóstico
├── migrar_datos.bat           # Migración entre versiones
├── config.example.json        # Configuración de ejemplo
├── requirements.txt           # Dependencias
├── CHANGELOG.md               # Historial de cambios
└── README.md
```

## Funcionamiento técnico

El proyecto utiliza principalmente:

- **Python** para la lógica de automatización.
- **Playwright** para controlar el navegador.
- **SQLite** para registrar archivos procesados.
- Extracción de identificadores internos de cursos de Blackboard Ultra.
- Detección de enlaces de descarga internos.
- Recorrido controlado del contenido para evitar entrar en páginas como Mensajes o Asistencia.
- Normalización de nombres para crear carpetas válidas en Windows.

## Limitaciones

- Blackboard Ultra cambia según la institución y puede modificar su interfaz.
- Algunos recursos externos pueden estar alojados en OneDrive, Panopto u otras herramientas LTI.
- El programa solo puede descargar contenido disponible para la cuenta autenticada.
- No evade permisos, controles de acceso, CAPTCHA ni autenticación adicional.
- Los enlaces externos pueden requerir tratamiento específico.
- Una actualización de Blackboard podría requerir adaptar selectores o rutas internas.

## Uso responsable

Utiliza esta herramienta únicamente:

- Con tu propia cuenta.
- Sobre cursos a los que tienes acceso legítimo.
- Para respaldar y organizar materiales autorizados.
- Respetando las políticas de la universidad y los derechos de autor.

El programa no está diseñado para obtener contenido sin autorización ni para eludir controles de acceso.

## Resolución de problemas

### El programa no detecta cursos

- Comprueba que hayas iniciado sesión.
- Verifica que estés en la página principal de Blackboard Ultra.
- Revisa el período configurado.
- Ejecuta `diagnostico.bat`.

### Se queda inspeccionando contenido irrelevante

La versión actual filtra rutas de Mensajes, Lista, Asistencia, Calificaciones y Herramientas. Si aparece una nueva ruta problemática, genera un diagnóstico.

### No encuentro la carpeta de descarga

Revisa la línea `Carpeta de salida` al iniciar el programa o consulta `output_directory` dentro de `config.json`.

### Un archivo no se descarga

Puede tratarse de:

- Un visor HTML en lugar del archivo real.
- Un recurso alojado en un servicio externo.
- Un módulo que todavía no fue expandido.
- Un enlace que requiere permisos adicionales.

Ejecuta el modo diagnóstico y revisa los registros.

## Estado del proyecto

Versión actual: **0.6**

Esta versión incorpora mejoras realizadas a partir de pruebas reales sobre Blackboard UPCH:

- Detección correcta de tarjetas de curso.
- Recorrido de secciones anidadas.
- Extracción de enlaces internos.
- Filtrado de páginas no académicas.
- Mejora del rendimiento.
- Procesamiento independiente por curso y sección.

## Contribuciones

Las sugerencias, informes de errores y mejoras son bienvenidos mediante Issues o Pull Requests.

Al reportar un problema:

- Describe el comportamiento esperado.
- Indica la versión utilizada.
- Adjunta registros sanitizados.
- No publiques cookies, credenciales, sesiones ni archivos académicos privados.

## Autor

Desarrollado por [jjjmmamuel](https://github.com/jjjmmamuel).

## Licencia

Actualmente el proyecto no incluye una licencia explícita. Mientras no se agregue una, el código conserva todos los derechos por defecto.

Antes de aceptar contribuciones o fomentar reutilización pública, se recomienda elegir una licencia, por ejemplo MIT.
