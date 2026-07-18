# Historial de cambios

## v0.6

- Reemplaza los clics JavaScript por clics reales de Playwright.
- Corrige el falso positivo producido cuando React desmontaba temporalmente un control.
- Procesa cada carpeta o módulo una sola vez.
- Reduce las esperas por control de hasta cinco segundos a verificaciones breves.
- Reutiliza una sola pestaña para todos los documentos internos de un curso.
- Elimina la expansión completa del curso dentro de cada documento.
- Filtra archivos visibles del documento activo y usa un segundo barrido únicamente como respaldo.
- Evita atribuir archivos directos del curso al documento equivocado.
- Corrige rutas contaminadas entre unidades y sesiones.
- Añade tiempos de expansión e inspección en consola.
- Añade `probar_un_curso.bat` y la opción `--course`.
- Añade estadísticas `course_<id>_expansion_stats.json`.
- Eleva el límite de documentos internos a 120, pero con navegación rápida.
- 15 pruebas automatizadas.

## v0.5

- Filtró rutas de Mensajes, Lista, Asistencia y Herramientas.
- Limitó la navegación a páginas exactas `/outline/edit/document/<id>`.

## v0.4

- Detectó enlaces binarios `/bbcswebdav/`.
- Intentó expandir carpetas y módulos recursivamente.
