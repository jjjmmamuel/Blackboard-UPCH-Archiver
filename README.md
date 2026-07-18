# Blackboard UPCH Archiver v0.6

Herramienta para Windows que descarga y organiza materiales de Blackboard Learn Ultra de la UPCH usando una sesión local del navegador. No guarda tu contraseña en el código.

## Qué corrige esta versión

El diagnóstico `dgns5.zip` mostró dos problemas concretos de la v0.5:

1. La apertura de carpetas se hacía con un clic JavaScript. React reemplazaba el elemento durante el clic y el programa interpretaba esa desaparición momentánea como éxito, aunque el control reapareciera cerrado.
2. Cada documento interno se abría en una pestaña nueva y el programa volvía a recorrer y expandir todo el curso. Por eso una sola materia podía tardar varios minutos y parecía haberse congelado.

La v0.6 cambia la estrategia:

- usa clics reales de Playwright sobre cada carpeta o módulo;
- procesa cada control una sola vez;
- no exige que todas las secciones permanezcan abiertas al final: basta con que su contenido haya sido cargado;
- reutiliza una sola pestaña para los documentos internos;
- no vuelve a expandir todo el curso dentro de cada documento;
- inspecciona solo archivos del documento activo;
- mantiene Mensajes, Lista, Asistencia y Herramientas fuera del recorrido;
- muestra tiempos y avance en la consola;
- permite probar un solo curso antes de ejecutar todo el periodo.

## Actualizar desde la v0.5

1. Descomprime la v0.6 en una carpeta nueva.
2. Ejecuta `migrar_datos.bat`.
3. Arrastra la carpeta completa de la v0.5 y pulsa Enter.
4. Primero ejecuta `probar_un_curso.bat`.
5. Escribe, por ejemplo, `CALCULO` o `BASES DE DATOS`.
6. Cuando ese curso termine correctamente, ejecuta `ejecutar.bat` para procesar los ocho cursos.

La migración copia:

```text
config.json
data/browser-profile/
data/manifest.sqlite3
```

No compartas `data/browser-profile`: contiene cookies de tu sesión autenticada.

## Instalación nueva

1. Instala Python 3.11 o superior y marca **Add Python to PATH**.
2. Ejecuta `instalar.bat`.
3. Ejecuta `probar_un_curso.bat` o `ejecutar.bat`.
4. Inicia sesión manualmente cuando se abra Blackboard.

## Archivos principales

- `probar_un_curso.bat`: procesa solo una materia para validar rápidamente.
- `ejecutar.bat`: procesa todos los cursos del periodo configurado.
- `diagnostico.bat`: guarda HTML, capturas, controles y enlaces sin descargar.
- `migrar_datos.bat`: conserva la sesión y el historial de versiones anteriores.

## Salida esperada

```text
UPCH/Blackboard/2026/
└── CALCULO INTEGRAL PARA INGENIERIA/
    ├── Información del curso/
    │   ├── Calendario de Evaluaciones 26-1.pdf
    │   ├── Horario y Salones.pdf
    │   └── Sílabo.pdf
    └── Material del Curso/
        └── Tópicos de Cálculo/
            ├── Tópicos de cálculo 2.pdf
            └── Tópicos de cálculo 3.pdf
```

## Diagnóstico seguro

Si algo vuelve a fallar, ejecuta `diagnostico.bat` y comparte la carpeta más reciente dentro de `diagnostics`.

No compartas:

```text
data/
config.json
```

## Limitaciones

- SharePoint, Google Drive, Panopto, Zoom, SCORM y otras integraciones externas pueden requerir adaptadores propios.
- Solo se descargan materiales publicados y autorizados para la cuenta utilizada.
- Blackboard puede cambiar su interfaz; los diagnósticos permiten ajustar el programa con evidencia.
